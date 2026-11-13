from pathlib import Path
from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_core.tools import tool
from langchain_openai import OpenAIEmbeddings
from app.monitor import emit

load_dotenv()
POLICY_FOLDER = Path(__file__).resolve().parent.parent / "data" / "policies"


def load_chunks(folder=POLICY_FOLDER, size=800, overlap=150) -> list[Document]:
    docs = []
    for path in sorted(Path(folder).glob("*.md")):
        text = path.read_text(encoding="utf-8")
        for i in range(0, len(text), size - overlap):
            docs.append(Document(text[i:i + size], metadata={"source": path.name, "start": i}))
    return docs


_stores: dict = {}


def get_store(size=800, overlap=150) -> InMemoryVectorStore:
    """One vector store per chunk setting, built the first time it is needed (embedding costs a call)."""
    if (size, overlap) not in _stores:
        store = InMemoryVectorStore(OpenAIEmbeddings(model="text-embedding-3-small"))
        store.add_documents(load_chunks(size=size, overlap=overlap))
        _stores[(size, overlap)] = store
    return _stores[(size, overlap)]


def retrieve_docs(query: str, k: int = 4, size: int = 800, overlap: int = 150) -> list[dict]:
    return [{"source": d.metadata["source"], "text": d.page_content}
            for d in get_store(size, overlap).similarity_search(query, k=k)]


@tool
def search_policies(query: str) -> list[dict]:
    """Search university regulations (withdrawal, thesis, plagiarism, AI use, ethics approval, data,
    authorship, library, funding, supervisor, leave, grade appeals, extensions). Returns passages with their source file names."""
    docs = retrieve_docs(query)
    emit("retrieval", where="search_policies", n_docs=len(docs), sources=sorted({d["source"] for d in docs}))
    return docs
