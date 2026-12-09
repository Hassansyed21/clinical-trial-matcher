"""Create/update persistent ChromaDB index from data/trials.json."""
import json
from pathlib import Path
import chromadb
from sentence_transformers import SentenceTransformer

DATA_FILE=Path("data/trials.json")
DB_DIR=Path("chroma_db")
COLLECTION="clinical_trials"
MODEL_NAME="sentence-transformers/all-MiniLM-L6-v2"
BATCH_SIZE=64

def trial_text(t):
    return "\n".join([
      "Title: "+(t.get("title") or ""),
      "Conditions: "+", ".join(t.get("conditions") or []),
      "Summary: "+(t.get("brief_summary") or ""),
      "Eligibility criteria: "+(t.get("eligibility_criteria") or "")
    ])

def main():
    if not DATA_FILE.exists(): raise SystemExit("Missing data/trials.json. Run python fetch_trials.py")
    trials=json.loads(DATA_FILE.read_text(encoding="utf-8"))
    trials=[t for t in trials if t.get("nct_id") and (t.get("eligibility_criteria") or "").strip()]
    if not trials: raise SystemExit("No trials with eligibility criteria found.")
    print(f"Loading embedding model {MODEL_NAME}...")
    model=SentenceTransformer(MODEL_NAME)
    client=chromadb.PersistentClient(path=str(DB_DIR))
    collection=client.get_or_create_collection(COLLECTION,metadata={"hnsw:space":"cosine"})
    for start in range(0,len(trials),BATCH_SIZE):
        batch=trials[start:start+BATCH_SIZE]
        embeddings=model.encode([trial_text(t) for t in batch],normalize_embeddings=True).tolist()
        collection.upsert(
          ids=[t["nct_id"] for t in batch],
          documents=[trial_text(t) for t in batch],
          embeddings=embeddings,
          metadatas=[{"nct_id":t["nct_id"],"title":(t.get("title") or "")[:1000],
            "conditions":", ".join(t.get("conditions") or [])[:1500],
            "phase":", ".join(t.get("phase") or [])} for t in batch])
        print(f"Indexed {min(start+BATCH_SIZE,len(trials))}/{len(trials)}")
    print(f"Done. Collection contains {collection.count()} trials.")
if __name__=="__main__": main()
