"""Streamlit frontend for the PDF Chatbot.

A clean, chat-style UI with:
  * a sidebar for drag-and-drop multi-PDF upload,
  * a typing indicator while the backend thinks,
  * persistent chat history (per browser session), and
  * expandable source citations (filename + page + snippet).

The frontend is a thin client; all heavy lifting happens in the FastAPI backend.
"""

from __future__ import annotations

import os
import uuid
from typing import Any, Dict, List

import requests
import streamlit as st

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")
API = f"{BACKEND_URL}/api"
REQUEST_TIMEOUT = 120  # seconds

st.set_page_config(
    page_title="PDF Chatbot",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded",
)


# --------------------------------------------------------------------------- #
# Backend client helpers
# --------------------------------------------------------------------------- #
@st.cache_resource(show_spinner=False)
def get_session() -> requests.Session:
    """Reuse a single pooled HTTP session for all backend calls."""
    return requests.Session()


def backend_online() -> bool:
    """Return True if the backend health endpoint responds."""
    try:
        resp = get_session().get(f"{API}/health", timeout=5)
        return resp.ok
    except requests.RequestException:
        return False


def upload_files(files: List[Any]) -> Dict[str, Any] | None:
    """Send selected PDFs to the backend for ingestion."""
    multipart = [("files", (f.name, f.getvalue(), "application/pdf")) for f in files]
    try:
        resp = get_session().post(
            f"{API}/upload", files=multipart, timeout=REQUEST_TIMEOUT
        )
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException as exc:
        st.error(f"Upload failed: {exc}")
        return None


def ask_question(question: str, session_id: str) -> Dict[str, Any] | None:
    """Send a chat question to the backend and return the JSON answer."""
    try:
        resp = get_session().post(
            f"{API}/chat",
            json={"question": question, "session_id": session_id},
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException as exc:
        st.error(f"Request failed: {exc}")
        return None


def list_documents() -> List[Dict[str, Any]]:
    """Fetch the list of currently indexed documents."""
    try:
        resp = get_session().get(f"{API}/documents", timeout=10)
        resp.raise_for_status()
        return resp.json().get("documents", [])
    except requests.RequestException:
        return []


def reset_knowledge_base() -> bool:
    """Ask the backend to delete all indexed documents."""
    try:
        resp = get_session().delete(f"{API}/documents", timeout=30)
        resp.raise_for_status()
        return True
    except requests.RequestException as exc:
        st.error(f"Reset failed: {exc}")
        return False


# --------------------------------------------------------------------------- #
# Session state
# --------------------------------------------------------------------------- #
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "messages" not in st.session_state:
    # Each message: {"role": "user"|"assistant", "content": str, "citations": list}
    st.session_state.messages = []
if "processed_files" not in st.session_state:
    st.session_state.processed_files = set()


# --------------------------------------------------------------------------- #
# Sidebar — upload & document management
# --------------------------------------------------------------------------- #
def render_sidebar() -> None:
    with st.sidebar:
        st.header("📚 Your Documents")

        online = backend_online()
        st.caption(
            f"Backend: {'🟢 online' if online else '🔴 offline'}  ·  `{BACKEND_URL}`"
        )

        uploaded = st.file_uploader(
            "Drag & drop PDF files",
            type=["pdf"],
            accept_multiple_files=True,
            help="Upload one or more PDFs to chat with.",
            disabled=not online,
        )

        if uploaded and st.button("⚙️ Process documents", use_container_width=True):
            # Only send files we have not already processed this session.
            new_files = [
                f for f in uploaded if f.name not in st.session_state.processed_files
            ]
            if not new_files:
                st.info("These files were already processed.")
            else:
                with st.spinner("Extracting text, chunking and embedding…"):
                    result = upload_files(new_files)
                if result:
                    for item in result.get("files", []):
                        icon = {"ingested": "✅", "duplicate": "♻️", "failed": "❌"}.get(
                            item["status"], "•"
                        )
                        st.write(
                            f"{icon} **{item['filename']}** — {item['status']}"
                            + (f" ({item['chunks']} chunks)" if item["chunks"] else "")
                        )
                        if item["status"] == "failed":
                            # Surface the reason (e.g. OpenAI quota) instead of a
                            # silent failure, and allow re-trying after a fix.
                            st.error(item.get("detail") or "Ingestion failed.")
                        else:
                            st.session_state.processed_files.add(item["filename"])
                    st.success(result.get("message", "Done."))

        st.divider()
        st.subheader("Indexed documents")
        documents = list_documents()
        if documents:
            for doc in documents:
                st.markdown(
                    f"📄 **{doc['filename']}** — {doc['pages']} pages, "
                    f"{doc['chunks']} chunks"
                )
        else:
            st.caption("No documents indexed yet.")

        st.divider()
        col_a, col_b = st.columns(2)
        with col_a:
            if st.button("🧹 Clear chat", use_container_width=True):
                st.session_state.messages = []
                st.rerun()
        with col_b:
            if st.button("🗑️ Reset KB", use_container_width=True):
                if reset_knowledge_base():
                    st.session_state.processed_files.clear()
                    st.session_state.messages = []
                    st.success("Knowledge base cleared.")
                    st.rerun()


# --------------------------------------------------------------------------- #
# Citations rendering
# --------------------------------------------------------------------------- #
def render_citations(citations: List[Dict[str, Any]]) -> None:
    if not citations:
        return
    with st.expander(f"📎 Sources ({len(citations)})"):
        for i, cite in enumerate(citations, start=1):
            page = cite.get("page")
            page_str = f", page {page}" if page else ""
            st.markdown(f"**[{i}] {cite['source']}{page_str}**")
            st.caption(cite.get("snippet", ""))


# --------------------------------------------------------------------------- #
# Main chat area
# --------------------------------------------------------------------------- #
def render_chat() -> None:
    st.title("📚 PDF Chatbot")
    st.caption("Ask questions and get answers grounded in your uploaded PDFs.")

    # Replay history.
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message["role"] == "assistant":
                render_citations(message.get("citations", []))

    prompt = st.chat_input("Ask a question about your documents…")
    if not prompt:
        return

    # Echo the user's message.
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Assistant turn with a typing indicator.
    with st.chat_message("assistant"):
        with st.spinner("Thinking…"):
            data = ask_question(prompt, st.session_state.session_id)

        if data is None:
            answer = "⚠️ Sorry, I couldn't reach the backend. Please try again."
            citations: List[Dict[str, Any]] = []
        else:
            answer = data.get("answer", "")
            citations = data.get("citations", [])

        st.markdown(answer)
        render_citations(citations)

    st.session_state.messages.append(
        {"role": "assistant", "content": answer, "citations": citations}
    )


# --------------------------------------------------------------------------- #
# Entrypoint
# --------------------------------------------------------------------------- #
def main() -> None:
    render_sidebar()
    render_chat()


if __name__ == "__main__":
    main()
