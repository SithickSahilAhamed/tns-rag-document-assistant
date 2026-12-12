"""Start with `python -m streamlit run app.py`."""

import os
from pathlib import Path

import streamlit as st

from rag import (
    DEFAULT_DOCUMENTS,
    MAX_QUESTION_LENGTH,
    Assistant,
    RagError,
    Reply,
    document_paths,
)

EXAMPLES = (
    "Why is Venus hotter than Mercury?",
    "What makes Mars look red?",
    "What are Saturn's rings made of?",
)


def show_reply(reply: Reply) -> None:
    with st.chat_message("assistant"):
        st.text(reply.text)
        for citation in reply.citations:
            chunk = reply.matches[citation - 1].chunk
            with st.expander(f"[{citation}] {chunk.title} · {chunk.location}"):
                st.text(chunk.text)
                if chunk.url:
                    st.link_button("Open original source", chunk.url)


st.set_page_config(page_title="Document Q&A", page_icon="📚", layout="centered")
directory = Path(os.getenv("RAG_DOCUMENTS", str(DEFAULT_DOCUMENTS))).expanduser()
st.session_state.setdefault("turns", [])

try:
    paths = document_paths(directory)
except RagError as error:
    st.error(str(error))
    st.stop()

with st.sidebar:
    st.header("Reference library")
    st.caption(f"{len(paths)} documents · local search")
    for path in paths:
        st.text(path.stem.replace("_", " ").title())
    st.divider()
    if st.button("Clear conversation", width="stretch", disabled=not st.session_state.turns):
        st.session_state.turns.clear()
        st.rerun()

st.title("Document Q&A")
if directory.resolve() == DEFAULT_DOCUMENTS:
    st.markdown("Ask about the eight planets and open the source passages behind each answer.")
else:
    st.markdown("Ask a question about your document collection and review the cited passages.")

example = None
if not st.session_state.turns and directory.resolve() == DEFAULT_DOCUMENTS:
    st.caption("Try a question")
    columns = st.columns(3)
    for column, question in zip(columns, EXAMPLES):
        if column.button(question, width="stretch"):
            example = question

for question, reply in st.session_state.turns:
    with st.chat_message("user"):
        st.text(question)
    show_reply(reply)

entered = st.chat_input("Ask a stand-alone question about the documents", max_chars=MAX_QUESTION_LENGTH)
question = entered or example
if question:
    try:
        with st.spinner("Searching the library and writing an answer…"):
            reply = Assistant.open(directory).ask(question)
    except Exception as error:
        st.error(str(error) if isinstance(error, RagError) else f"Could not process the library: {error}")
    else:
        st.session_state.turns.append((question, reply))
        st.rerun()
