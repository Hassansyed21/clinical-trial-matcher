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

## Deploy to Cloudflare Workers + Containers

This repository includes a Docker image and a Cloudflare Worker proxy for running the Streamlit server in Cloudflare Containers. This is **not** a Cloudflare Pages static-site deployment.

### Requirements
- A Cloudflare account with the **Workers Paid** plan (Cloudflare Containers are not available on the Free plan).
- A GitHub connection in Cloudflare Workers Builds.
- A newly created OpenAI API key. Do not reuse a key that has been exposed.
- The Docker image build downloads up to 500 recruiting studies and the Sentence-Transformers model, then builds the ChromaDB index into the image. The first build can take several minutes and may be large.

### Deploy using Workers Builds
1. In Cloudflare, open **Workers & Pages** and choose **Create application → Connect to Git**.
2. Select `Hassansyed21/clinical-trial-matcher` and the production branch.
3. Set the deploy command to `npx wrangler deploy`. Keep the project root as the build root.
4. In the Worker settings, open **Settings → Variables and Secrets**. Add `OPENAI_API_KEY` as a **Secret** and paste your newly rotated key there. Optionally add `OPENAI_MODEL` as a text variable with value `gpt-4.1-mini`.
5. Save the settings and trigger a deployment. Confirm the container image build and Worker deployment both succeed.
6. Open the generated `*.workers.dev` URL. The `/healthz` path should return a small JSON health response; the root path opens the Streamlit app.
7. To use a custom domain, open the Worker’s **Settings → Domains & Routes** and attach a domain already active in your Cloudflare account.

The Worker forwards requests (including Streamlit WebSocket traffic) to a single Container instance. The app is configured with a 4 GB `standard-1` container and a 20-minute inactivity timeout. The first container start can take time while the app initializes.

### Important deployment notes
- Never put API keys in GitHub files, Docker build arguments, or the repository.
- The Docker image contains the trial snapshot and ChromaDB index created at build time. Rebuild and redeploy to refresh the snapshot.
- This is a research/demo application. Use synthetic patient profiles; do not enter identifiable patient information.
