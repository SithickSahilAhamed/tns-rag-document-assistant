"""Start with `python -m streamlit run app.py`."""

import json
import os
from pathlib import Path

import streamlit as st

from rag import DEFAULT_DOCUMENTS, MAX_QUESTION_LENGTH, Assistant, RagError, Reply, document_paths
from topic import TOPIC_REDIRECT, space_question

UI = Path(__file__).resolve().parent / "frontend"
PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
EXAMPLES = (
    {"planet": "Saturn", "question": "What are Saturn's rings made of?"},
    {"planet": "Mars", "question": "Why does Mars look red?"},
    {"planet": "Venus", "question": "Why is Venus the hottest planet?"},
    {"planet": "Neptune", "question": "How fast are Neptune's winds?"},
)


def library_entries(paths: list[Path], sample: bool) -> list[dict]:
    metadata_path = paths[0].parent / "sources.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
    if sample:
        order = {f"{planet.lower()}.txt": index for index, planet in enumerate(PLANETS)}
        paths = sorted(paths, key=lambda path: order.get(path.name, len(order)))
    return [
        {
            "name": path.stem.replace("_", " ").title(),
            "filename": path.name,
            "title": metadata.get(path.name, {}).get("title", path.name),
            "url": metadata.get(path.name, {}).get("url", ""),
            "preview": path.read_text(encoding="utf-8-sig") if sample and path.suffix == ".txt" else "",
        }
        for path in paths
    ]


def handle_action() -> None:
    action = st.session_state["orbit"].action
    if not isinstance(action, dict):
        return
    st.session_state.revision += 1
    st.session_state.notice = ""
    if action.get("kind") == "reset":
        st.session_state.turns.clear()
        return
    question = action.get("question", "")
    if action.get("kind") != "ask" or not isinstance(question, str):
        return
    question = question.strip()
    if not question:
        return
    try:
        query = space_question(question) if sample else question
        reply = Assistant.open(directory).ask(query) if query else Reply(TOPIC_REDIRECT, (), [])
    except RagError as error:
        st.session_state.notice = str(error)
        return
    except Exception as error:
        st.session_state.notice = f"Could not process the library: {error}"
        return

    sources = []
    for number in reply.citations:
        chunk = reply.matches[number - 1].chunk
        sources.append({
            "number": number,
            "title": chunk.title,
            "location": chunk.location,
            "url": chunk.url,
            "text": chunk.text,
        })
    st.session_state.turns.append({"question": question, "answer": reply.text, "sources": sources})


st.set_page_config(page_title="Orbit — Document Q&A", page_icon="🪐", layout="wide")
st.html(UI / "streamlit.css")
directory = Path(os.getenv("RAG_DOCUMENTS", str(DEFAULT_DOCUMENTS))).expanduser()
sample = directory.resolve() == DEFAULT_DOCUMENTS
st.session_state.setdefault("turns", [])
st.session_state.setdefault("notice", "")
st.session_state.setdefault("revision", 0)

try:
    library = library_entries(document_paths(directory), sample)
except (RagError, OSError, ValueError) as error:
    library = []
    st.session_state.notice = str(error)

orbit = st.components.v2.component(
    "orbit_workspace",
    html=(UI / "workspace.html").read_text(encoding="utf-8"),
    css=(UI / "workspace.css").read_text(encoding="utf-8"),
    js=(UI / "workspace.js").read_text(encoding="utf-8"),
)
orbit(
    key="orbit",
    data={
        "sample": sample,
        "library": library,
        "examples": EXAMPLES if sample and library else [],
        "turns": st.session_state.turns,
        "notice": st.session_state.notice,
        "revision": st.session_state.revision,
        "limit": MAX_QUESTION_LENGTH,
    },
    on_action_change=handle_action,
)
