# Document Q&A Assistant Using RAG

A local Streamlit chat app that answers questions from documents and shows the passages used in each answer. The sample library contains eight short, attributed summaries of NASA Science's planet reference pages. Inference runs on your computer through Ollama.

## Run the demo

Install Python 3.11–3.14 and [Ollama](https://ollama.com/download). Start Ollama. If it is not already running, run `ollama serve` in a separate terminal. From this repository, run the following commands in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
ollama pull all-minilm:22m
ollama pull smollm2:135m-instruct-q4_K_M
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501) and try “What are Saturn's rings made of?” Select a citation to inspect its passage in the Sources panel, or select a planet in the library to read its reference. Each question is processed independently, so include the planet's name when asking a follow-up.

The solar-system demo accepts questions about planets and space. Greetings and unrelated messages get a prompt to ask an astronomy question. Answers still depend on evidence in the bundled planet references.

The demo uses the [Cassini portrait of Saturn](https://science.nasa.gov/photojournal/the-greatest-saturn-portrait-yet/), credited to NASA/JPL/Space Science Institute.

## Netlify demo

The [hosted Orbit demo](https://tnsplanet.netlify.app/) uses the same interface and bundled library. In the web version, the browser searches the reference passages and quotes the best matches with citations. It can use MiniLM for semantic search when the browser model finishes loading. Questions are processed on the device, and the first visit may download model files from Hugging Face.

Netlify runs `python build_netlify.py` and publishes `dist/`. This build uses the Python standard library. To preview it locally, run the build and then `python -m http.server 8000 --bind 127.0.0.1 --directory dist`.

On macOS or Linux, use `.venv/bin/python` as the virtual environment's Python executable. The two model downloads total about 151 MB. Once dependencies and weights are available, answering questions requires only the local Ollama server.

## How it works

1. Load UTF-8 text and extract text-based PDF pages with `pypdf`. Keep filename, passage number, PDF page number, and optional source metadata.
2. Keep paragraphs together where possible. Split paragraphs longer than 72 words into overlapping windows with 20 shared words. Embed the source title and passage together with Ollama's [MiniLM model](https://ollama.com/library/all-minilm).
3. Store normalized embeddings in FAISS `IndexFlatIP`. Cache the index locally based on its inputs, then retrieve the four closest passages by cosine similarity.
4. Select the most relevant sentences in the leading passages and give them to [SmolLM2 135M Q4_K_M](https://ollama.com/library/smollm2:135m-instruct-q4_K_M). The app abstains if the best passage scores below 0.40 or the model reports insufficient information. If the generated response changes numbers or drops too many content words from the evidence, the app quotes the selected sentences. Citations come from the passages supplied to the model.

## Evaluation

The [test set](evaluation/questions.json) contains 12 questions with expected answers and source files. Ten are answerable from the corpus and two test whether the model abstains. The [recorded run](evaluation/results.json) includes every reply, retrieval rank, similarity, citation, and timing. The [project report](report.pdf) explains the design, results, and limitations.

Reproduce the evaluation against the sample corpus.

```powershell
.\.venv\Scripts\python.exe evaluate.py --output evaluation/reproduction.json
```

The script measures source-level retrieval recall at four, expected source coverage in citations, answer pattern matches, and correct abstentions. Pattern matches are a quick regression check. Compare the full answer with its cited excerpts to judge factual grounding.

## Use a different document collection

Set `RAG_DOCUMENTS` to a folder of `.txt` and searchable `.pdf` files, then start the app. For optional display titles and original HTTPS links, add a `sources.json` mapping like the one in [documents](documents/sources.json). Documents without an entry cite their filename and passage or page. Scanned PDFs need OCR before they can be indexed. The app detects corpus changes and builds the matching index automatically.

```powershell
$env:RAG_DOCUMENTS = 'C:\path\to\reference-documents'
.\.venv\Scripts\python.exe -m streamlit run app.py
```

To try a different local instruction model, pull it with Ollama and set `RAG_ANSWER_MODEL` to the installed tag. Delete the generated `.rag-cache/` folder if you replace an embedding model under its existing tag.
