"""Semantic retrieval from the persistent ChromaDB index."""
from pathlib import Path
import chromadb
from sentence_transformers import SentenceTransformer

MODEL_NAME="sentence-transformers/all-MiniLM-L6-v2"

class TrialMatcher:
    def __init__(self,db_path="chroma_db"):
        path=Path(db_path)
        if not path.exists(): raise RuntimeError("Vector DB missing. Run python embed_trials.py.")
        self.model=SentenceTransformer(MODEL_NAME)
        self.client=chromadb.PersistentClient(path=str(path))
        try: self.collection=self.client.get_collection("clinical_trials")
        except Exception as exc: raise RuntimeError("Clinical trial index missing. Run python embed_trials.py.") from exc
        if self.collection.count()==0: raise RuntimeError("Clinical trial index is empty.")

    def find_matches(self,patient_profile,top_k=20):
        vector=self.model.encode([patient_profile],normalize_embeddings=True).tolist()[0]
        result=self.collection.query(query_embeddings=[vector],n_results=min(top_k,self.collection.count()),
            include=["metadatas","distances","documents"])
        ids=(result.get("ids") or [[]])[0]
        distances=(result.get("distances") or [[]])[0]
        raw=[{"nct_id":nct,"similarity":max(0.0,min(1.0,1.0-float(distance)))}
             for nct,distance in zip(ids,distances)]
        path=Path("data/trials.json")
        if not path.exists(): raise RuntimeError("Missing data/trials.json. Run python fetch_trials.py.")
        records=__import__("json").loads(path.read_text(encoding="utf-8"))
        by_id={t.get("nct_id"):t for t in records}
        return [{"trial":by_id[x["nct_id"]],"similarity":x["similarity"]}
                for x in raw if x["nct_id"] in by_id]
