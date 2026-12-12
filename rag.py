"""Local document loading, vector retrieval, and grounded answer generation."""

import hashlib
import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import faiss
import numpy as np
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
DEFAULT_DOCUMENTS = ROOT / "documents"
CACHE_DIR = ROOT / ".rag-cache"
EMBEDDING_MODEL = "all-minilm:22m"
ANSWER_MODEL = os.getenv("RAG_ANSWER_MODEL", "smollm2:135m-instruct-q4_K_M")
CHUNK_WORDS = 72
OVERLAP_WORDS = 20
TOP_K = 4
MIN_SIMILARITY = 0.40
MIN_TERM_COVERAGE = 0.55
MAX_QUESTION_LENGTH = 600
ABSTENTION = "I couldn't find enough information in the documents to answer that."
COMMON_WORDS = set("about after also and are because before can for from has have into its most one some than that the their them these they this through was were when which while with".split())
ANSWER_EXAMPLES = """Passage: Ada moved to Paris in 2014 to study physics. In 2021 she moved to Lyon.
Question: When did Ada move to Paris?
Answer: Ada moved to Paris in 2014.

Passage: The library opens at noon on Saturdays.
Question: What time does the library close on Saturday?
Answer: Unknown.

Passage: The room warms up because a radiator transfers heat to the surrounding air.
Question: What makes the room warm up?
Answer: Heat from the radiator warms the surrounding air.

Passage: The oak tree is 20 meters tall. The apple tree is 5 meters tall.
Question: How tall are the oak and apple trees?
Answer: The oak is 20 meters tall and the apple tree is 5 meters tall.

"""


class RagError(RuntimeError):
    """An actionable error for the app or evaluation command."""


@dataclass(frozen=True)
class Chunk:
    source: str
    title: str
    url: str
    page: int | None
    number: int
    text: str

    @property
    def location(self) -> str:
        if self.page is not None:
            return f"{self.source}, page {self.page}, passage {self.number}"
        return f"{self.source}, passage {self.number}"


@dataclass(frozen=True)
class Match:
    chunk: Chunk
    score: float


@dataclass(frozen=True)
class Reply:
    text: str
    citations: tuple[int, ...]
    matches: list[Match]
    used_excerpt: bool = False


def document_paths(directory: Path) -> list[Path]:
    paths = sorted(
        path for path in directory.glob("*")
        if path.is_file() and path.suffix.lower() in {".txt", ".pdf"}
    )
    if not paths:
        raise RagError(f"Add at least one UTF-8 .txt or text-based .pdf file to {directory}.")
    return paths


def passages(text: str):
    for paragraph in re.split(r"\n\s*\n", text):
        words = paragraph.split()
        for start in range(0, len(words), CHUNK_WORDS - OVERLAP_WORDS):
            end = start + CHUNK_WORDS
            yield " ".join(words[start:end])
            if end >= len(words):
                break


def load_chunks(paths: list[Path], metadata_path: Path) -> list[Chunk]:
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
    chunks = []
    for path in paths:
        info = metadata.get(path.name, {})
        title = info.get("title", path.stem.replace("_", " "))
        url = info.get("url", "")
        if url and (urlsplit(url).scheme != "https" or not urlsplit(url).hostname):
            raise RagError(f"Use an HTTPS source URL for {path.name} in sources.json.")
        if path.suffix.lower() == ".pdf":
            pages = [(number, page.extract_text() or "") for number, page in enumerate(PdfReader(path).pages, 1)]
        else:
            pages = [(None, path.read_text(encoding="utf-8-sig"))]

        first_chunk = len(chunks)
        for page, text in pages:
            for number, passage in enumerate(passages(text), 1):
                chunks.append(Chunk(path.name, title, url, page, number, passage))
        if len(chunks) == first_chunk:
            raise RagError(f"No extractable text in {path.name}. Apply OCR first if it is scanned.")
    return chunks


def ollama(endpoint: str, payload: dict) -> dict:
    request = Request(
        f"http://127.0.0.1:11434/api/{endpoint}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=120) as response:
            return json.load(response)
    except HTTPError as error:
        if error.code == 404:
            raise RagError(f"Download the local model with `ollama pull {payload['model']}`.") from error
        detail = error.read(1000).decode("utf-8", errors="replace")
        raise RagError(f"Ollama returned HTTP {error.code}. {detail}") from error
    except (URLError, TimeoutError) as error:
        raise RagError("Ollama is unreachable or timed out. Check that `ollama serve` is running locally.") from error


def embed(texts: list[str]) -> np.ndarray:
    result = ollama("embed", {"model": EMBEDDING_MODEL, "input": texts, "truncate": False})
    vectors = np.ascontiguousarray(result["embeddings"], dtype=np.float32)
    faiss.normalize_L2(vectors)
    return vectors


def focus_excerpts(question: str, matches: list[Match]) -> tuple[list[str], tuple[int, ...]]:
    best_score = matches[0].score
    excerpts = []
    citations = []
    for number, match in enumerate(matches, 1):
        if match.score < best_score * 0.90:
            break
        sentences = re.split(r"(?<=[.!?])\s+", match.chunk.text)
        vectors = embed([question] + [f"{match.chunk.title}\n{sentence}" for sentence in sentences])
        best = int((vectors[1:] @ vectors[0]).argmax())
        excerpt = sentences[best]
        if excerpt.lower().startswith(("this ", "these ", "that ")):
            excerpt = " ".join(sentences[max(0, best - 1):best + 2])
        excerpts.append(excerpt)
        citations.append(number)
    return excerpts, tuple(citations)


def quantities(text: str) -> set[str]:
    return set(re.findall(r"\b\d+(?:\.\d+)?\b", text.replace(",", "")))


def content_words(text: str) -> set[str]:
    return set(re.findall(r"\b[^\W\d_]{3,}\b", text.casefold())) - COMMON_WORDS


class Assistant:
    def __init__(self, chunks: list[Chunk], index: faiss.Index):
        self.chunks = chunks
        self.index = index

    @classmethod
    def open(cls, directory: Path = DEFAULT_DOCUMENTS) -> "Assistant":
        paths = document_paths(directory)
        metadata_path = directory / "sources.json"
        chunks = load_chunks(paths, metadata_path)
        payload = json.dumps(
            {"embedding_model": EMBEDDING_MODEL, "chunks": [asdict(chunk) for chunk in chunks]},
            ensure_ascii=False,
        ).encode("utf-8")
        key = hashlib.sha256(payload).hexdigest()
        index_path = CACHE_DIR / f"{key}.faiss"
        if index_path.exists():
            return cls(chunks, faiss.deserialize_index(np.frombuffer(index_path.read_bytes(), dtype=np.uint8)))

        passages = [f"{chunk.title}\n{chunk.text}" for chunk in chunks]
        batches = [embed(passages[start:start + 32]) for start in range(0, len(passages), 32)]
        vectors = np.concatenate(batches)
        index = faiss.IndexFlatIP(vectors.shape[1])
        index.add(vectors)

        CACHE_DIR.mkdir(exist_ok=True)
        with NamedTemporaryFile(dir=CACHE_DIR, delete=False) as temporary:
            temporary.write(faiss.serialize_index(index).tobytes())
        temporary_path = Path(temporary.name)
        try:
            temporary_path.replace(index_path)
        finally:
            temporary_path.unlink(missing_ok=True)
        return cls(chunks, index)

    def retrieve(self, question: str, k: int = TOP_K) -> list[Match]:
        question = question.strip()
        if not question or len(question) > MAX_QUESTION_LENGTH:
            raise RagError(f"Enter a question of 1 to {MAX_QUESTION_LENGTH} characters.")
        if k < 1:
            raise ValueError("k must be positive")
        scores, indices = self.index.search(embed([question]), min(k, len(self.chunks)))
        return [Match(self.chunks[index], float(score)) for score, index in zip(scores[0], indices[0])]

    def ask(self, question: str) -> Reply:
        matches = self.retrieve(question)
        if matches[0].score < MIN_SIMILARITY:
            return Reply(ABSTENTION, (), matches)
        excerpts, citations = focus_excerpts(question, matches)
        evidence = " ".join(excerpts)
        response = ollama("generate", {
            "model": ANSWER_MODEL,
            "raw": True,
            "stream": False,
            "prompt": f"{ANSWER_EXAMPLES}Passage: {evidence}\nQuestion: {question}\nAnswer:",
            "options": {
                "temperature": 0,
                "seed": 42,
                "num_ctx": 2048,
                "num_predict": 100,
                "stop": ["\n"],
            },
        })
        text = response["response"].strip()
        if not text or text.lower().rstrip(".!?") in {"unknown", "i don't know"}:
            return Reply(ABSTENTION, (), matches)
        new_evidence_words = content_words(evidence) - content_words(question)
        words_retained = len(new_evidence_words & content_words(text))
        if (
            quantities(text) != quantities(evidence)
            or words_retained < len(new_evidence_words) * MIN_TERM_COVERAGE
            or response.get("done_reason") == "length"
        ):
            return Reply(evidence, citations, matches, used_excerpt=True)
        return Reply(text, citations, matches)
