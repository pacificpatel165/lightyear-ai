"""
Track S, Concept 5 — run this to build the spike's vector index.

Usage (from repo root, with the venv active):
    python -m src.retrieval.spike_index

Loads the 5 sample docs, chunks them (reusing Concept 4's naive chunker),
embeds each chunk locally, and stores everything in a persistent Chroma
collection. Rerunning this resets and rebuilds the collection each time,
so it's safe to run repeatedly while iterating.
"""

from src.ingestion.chunker import chunk_documents
from src.ingestion.sample_data import SAMPLE_DOCS
from src.retrieval.embedder import embed_texts
from src.retrieval.vector_store import add_chunks, get_collection, reset_collection


def main() -> None:
    reset_collection()
    collection = get_collection()

    records = chunk_documents(SAMPLE_DOCS, chunk_size=200, overlap=0)
    texts = [r["text"] for r in records]

    print(f"Embedding {len(texts)} chunks with all-MiniLM-L6-v2 (first run downloads the model)...")
    embeddings = embed_texts(texts)

    add_chunks(collection, records, embeddings)
    print(f"Stored {collection.count()} chunks in Chroma collection 'lightyear_spike' (chroma_db/).")


if __name__ == "__main__":
    main()
