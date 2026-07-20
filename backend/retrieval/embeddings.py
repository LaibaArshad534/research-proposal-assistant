from sentence_transformers import SentenceTransformer

model = SentenceTransformer("BAAI/bge-small-en-v1.5")

def embed_text(texts: list[str]):
    return model.encode(texts, normalize_embeddings=True)