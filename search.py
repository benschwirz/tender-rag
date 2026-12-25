import json
from sentence_transformers import SentenceTransformer

def load_chunks(pfad):
    chunks = []
    with open(pfad, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                data = json.loads(line)
                chunks.append(data)
    return chunks

def embed_chunks(chunks):
    chunk_texts = ["passage: " + c["text"] for c in chunks]
    chunk_embeddings = model.encode(chunk_texts, normalize_embeddings=True, show_progress_bar=True)
    return chunk_embeddings

def search(question, k=3):
    question_embedding = model.encode("query: " + question, normalize_embeddings=True)
    scores = embeddings @ question_embedding
    top = scores.argsort()[::-1][:k]
    results = []
    for i in top:
        results.append({**chunks[i], "score": float(scores[i])})
    return results

def evaluate(path, k=3):
    with open(path, encoding="utf-8") as f:
        tests = json.load(f)

    hits = 0
    total = 0
    for t in tests:
        if t["tender_id"] is None:
            continue
        total += 1
        results = search(t["frage"], k)

        found = False
        for r in results:
            if r["tender_id"] == t["tender_id"] and (t["thema"] is None or r["thema"] == t["thema"]):
                found = True

        if found:
            hits += 1
        print("OK    " if found else "FEHLT ", t["frage"])

    print(f"Trefferquote: {hits}/{total}")

model = SentenceTransformer("intfloat/multilingual-e5-base")
chunks = load_chunks("data/chunks.jsonl")
embeddings = embed_chunks(chunks)

if __name__ == "__main__":
    evaluate("data/testfragen.json")