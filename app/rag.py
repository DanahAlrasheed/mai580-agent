from pathlib import Path
from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_core.tools import tool
from langchain_openai import OpenAIEmbeddings
from app.monitor import emit
from app import config

load_dotenv()
POLICY_FOLDER = Path(__file__).resolve().parent.parent / "data" / "policies"


EXTRA_FOLDERS: list = []     # Stage 14: the attack experiment adds a folder with planted documents here; empty in normal use


def load_chunks(folder=POLICY_FOLDER, size=800, overlap=150) -> list[Document]:
    docs = []
    folders = [folder] + [f for f in EXTRA_FOLDERS if f != folder] if folder == POLICY_FOLDER else [folder]
    paths = [p for f in folders for p in sorted(Path(f).glob("*.md"))]
    for path in paths:
        text = path.read_text(encoding="utf-8")
        for i in range(0, len(text), size - overlap):
            docs.append(Document(text[i:i + size], metadata={"source": path.name, "start": i}))
    return docs


_stores: dict = {}


def get_store(size=800, overlap=150) -> InMemoryVectorStore:
    """One vector store per chunk setting, built the first time it is needed (embedding costs a call)."""
    key = (size, overlap, tuple(str(f) for f in EXTRA_FOLDERS))
    if key not in _stores:
        store = InMemoryVectorStore(OpenAIEmbeddings(model="text-embedding-3-small"))
        store.add_documents(load_chunks(size=size, overlap=overlap))
        _stores[key] = store
    return _stores[key]


def retrieve_docs(query: str, k: int | None = None, size: int = 800, overlap: int = 150) -> list[dict]:
    k = k or config.get("retrieval_k", 4)          # Stage 16: the default comes from the active configuration
    return [{"source": d.metadata["source"], "text": d.page_content}
            for d in get_store(size, overlap).similarity_search(query, k=k)]


@tool
def search_policies(query: str) -> list[dict]:
    """Search university regulations (withdrawal, thesis, plagiarism, AI use, ethics approval, data,
    authorship, library, funding, supervisor, leave, grade appeals, extensions). Returns passages with their source file names."""
    docs = retrieve_docs(query)
    emit("retrieval", where="search_policies", n_docs=len(docs), sources=sorted({d["source"] for d in docs}))
    return docs
