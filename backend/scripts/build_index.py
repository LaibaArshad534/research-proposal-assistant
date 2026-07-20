import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from backend.retrieval.sources import search_arxiv, search_openalex
from backend.retrieval.embeddings import embed_text
from backend.retrieval.vector_store import load_or_create_index, add_documents

# Adjust these to match your actual research area / expected user topics
TOPICS = [
    "diabetic retinopathy detection machine learning",
    "deep learning medical image analysis",
    "convolutional neural networks healthcare",
    "federated learning privacy",
    "research methodology survey design"
]

def run():
    index, metadata = load_or_create_index()
    added = 0
    for topic in TOPICS:
        print(f"Fetching papers for: {topic}")
        papers = search_arxiv(topic, 15) + search_openalex(topic, 15)
        texts = [p["abstract"] for p in papers if p.get("abstract")]
        valid_papers = [p for p in papers if p.get("abstract")]
        if not texts:
            continue
        embeddings = embed_text(texts)
        add_documents(index, metadata, embeddings, valid_papers)
        added += len(valid_papers)
    print(f"Done. Added {added} documents. Index now has {len(metadata)} total.")

if __name__ == "__main__":
    run()