import faiss
import numpy as np
import json
import os
import threading

INDEX_PATH = "backend/data/index.faiss"
META_PATH = "backend/data/meta.json"
DIM = 384  # bge-small output size

_write_lock = threading.Lock()


def load_or_create_index():
    if os.path.exists(INDEX_PATH):
        index = faiss.read_index(INDEX_PATH)
        with open(META_PATH) as f:
            metadata = json.load(f)
    else:
        index = faiss.IndexFlatIP(DIM)
        metadata = []
    return index, metadata


def save_index(index, metadata):
    faiss.write_index(index, INDEX_PATH)
    with open(META_PATH, "w") as f:
        json.dump(metadata, f)


def add_documents(index, metadata, embeddings, docs: list[dict]):
    with _write_lock:
        index.add(np.array(embeddings).astype("float32"))
        metadata.extend(docs)
        save_index(index, metadata)


def search(index, metadata, query_embedding, top_k=8):
    scores, ids = index.search(np.array([query_embedding]).astype("float32"), top_k)
    results = []
    for score, idx in zip(scores[0], ids[0]):
        if idx == -1:
            continue
        results.append({**metadata[idx], "score": float(score)})
    return results