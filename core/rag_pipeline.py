"""Persistent Chroma RAG isolated by document ID."""
import os
import re
import math
import hashlib
from pathlib import Path

CHROMA_DIR = os.getenv("SCHOLARFLOW_CHROMA_DIR", str(Path(__file__).resolve().parents[1] / "data" / ".chroma"))


def _embeddings():
    """Create deterministic local vectors without downloading a model at runtime."""
    return LocalEmbeddings()


class LocalEmbeddings:
    """Stable 384-dimensional word and character n-gram vectors."""
    dimensions = 384
    schema = "scholarflow-local-hash-v1"

    @staticmethod
    def _embed(text):
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        features = tokens + [token[i:i + 3] for token in tokens for i in range(max(1, len(token) - 2))]
        vector = [0.0] * LocalEmbeddings.dimensions
        for feature in features:
            digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "little") % LocalEmbeddings.dimensions
            vector[index] += 1.0 if digest[4] & 1 else -1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    def embed_documents(self, texts):
        return [self._embed(text) for text in texts]

    def embed_query(self, text):
        return self._embed(text)


def _ensure_embedding_schema(store):
    """Re-embed existing Chroma records once from their stored source text."""
    collection = store._collection
    metadata = collection.metadata or {}
    if metadata.get("embedding_schema") == LocalEmbeddings.schema:
        return
    rows = collection.get(include=["documents", "metadatas"])
    documents = rows.get("documents") or []
    metadatas = rows.get("metadatas") or []
    ids = rows.get("ids") or []
    if documents:
        collection.delete(ids=ids)
        store.add_texts(documents, metadatas=metadatas, ids=ids)
    collection.modify(metadata={**metadata, "embedding_schema": LocalEmbeddings.schema})


def _collection_name(doc_id):
    return "paper_" + "".join(c for c in doc_id.lower() if c.isalnum())[:48]


def index_document(doc_id, chunks):
    try:
        from langchain_chroma import Chroma
    except ImportError:
        try:
            from langchain_community.vectorstores import Chroma
        except ImportError as exc:
            raise RuntimeError("Chroma integration missing. Install langchain-chroma.") from exc
    try:
        store = Chroma(collection_name=_collection_name(doc_id), embedding_function=_embeddings(), persist_directory=CHROMA_DIR)
        _ensure_embedding_schema(store)
        if store._collection.count() == 0:
            ids = ["{}-{}".format(doc_id, i) for i in range(len(chunks))]
            store.add_documents(chunks, ids=ids)
        return store._collection.count()
    except Exception as exc:
        if isinstance(exc, RuntimeError):
            raise
        raise RuntimeError("Could not index this paper in ChromaDB: {}".format(exc)) from exc


def retrieve(doc_id, query, k=5):
    if not query.strip():
        return []
    try:
        from langchain_chroma import Chroma
    except ImportError:
        from langchain_community.vectorstores import Chroma
    try:
        store = Chroma(collection_name=_collection_name(doc_id), embedding_function=_embeddings(), persist_directory=CHROMA_DIR)
        _ensure_embedding_schema(store)
        return store.similarity_search(query, k=k)
    except Exception as exc:
        raise RuntimeError("Could not retrieve paper context from ChromaDB: {}".format(exc)) from exc


def delete_index(doc_id):
    try:
        from langchain_chroma import Chroma
        store = Chroma(collection_name=_collection_name(doc_id), embedding_function=_embeddings(), persist_directory=CHROMA_DIR)
        store.delete_collection()
    except Exception:
        pass


def format_context(docs):
    return "\n\n".join("[p. {}] {}".format(d.metadata.get("page", "?"), d.page_content) for d in docs)
