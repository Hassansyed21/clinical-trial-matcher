# AI Clinical Trial Matcher

A Streamlit demo that retrieves real recruiting studies from ClinicalTrials.gov, indexes trial descriptions and eligibility criteria with `all-MiniLM-L6-v2` + ChromaDB, and compares a free-text patient profile against retrieved criteria. Optional OpenAI assessment provides rule-by-rule reasoning.

> Research/demo aid only. Not medical advice, not a clinical decision-support system, and not a determination of actual eligibility. Never enter direct patient identifiers. Use synthetic profiles for demos.

## Requirements
- Python 3.10–3.12 recommended
- Internet access for trial/model downloads
- OpenAI API key (optional; without it, conservative keyword fallback is used)

## Windows PowerShell setup
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```
Edit `.env` and set `OPENAI_API_KEY=...`. Never commit `.env`.

## macOS/Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

## Download, index, run
```bash
python fetch_trials.py
python embed_trials.py
streamlit run app.py
```
The ingestion script pages through ClinicalTrials.gov API v2 recruiting studies and saves up to 500 (or all available if fewer) to `data/trials.json`. The embedding script indexes trials with eligibility criteria into persistent `chroma_db/`; reruns upsert by NCT ID.

## Matching pipeline
1. Embed patient profile with `all-MiniLM-L6-v2`.
2. Retrieve up to 20 nearest trials from ChromaDB.
3. OpenAI (default `gpt-4.1-mini`, configurable via `OPENAI_MODEL`) splits criteria into MET/FAIL/UNKNOWN rules.
4. If OpenAI is not configured or fails, use conservative keyword fallback; it is not equivalent to AI reasoning.
5. Sort by verdict, criteria met, then semantic similarity. Similarity is not an eligibility probability.

## Refresh data
```bash
python fetch_trials.py
python embed_trials.py
```
Always confirm current recruitment, sites and eligibility on the linked official ClinicalTrials.gov record.

## Troubleshooting
- Empty index: run ingestion, then embedding.
- API failures: check internet and retry later; ClinicalTrials.gov may throttle requests.
- Model download errors: check internet/disk space and rerun embedding.
- OpenAI errors: check key, API billing/access and model availability. Fallback is used on API/parse errors.
- PowerShell activation blocked: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.

## Privacy
Patient profile text is sent to OpenAI only when `OPENAI_API_KEY` is configured and eligibility evaluation runs. Review OpenAI terms and applicable privacy/organizational requirements before entering any personal information. For demos, use synthetic data. No payment, UPI or Razorpay functionality is included.
