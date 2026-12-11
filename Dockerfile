FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/opt/huggingface \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_PORT=8501

WORKDIR /app

# Install the pinned CPU-only PyTorch wheel first. This prevents pip from
# selecting a CUDA-enabled wheel and downloading NVIDIA runtime libraries.
COPY requirements.txt .
RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir --index-url https://pypi.org/simple --extra-index-url https://download.pytorch.org/whl/cpu torch==2.9.0+cpu \
    && python -m pip install --no-cache-dir -r requirements.txt

COPY . .

# Keep the trial corpus and embedding index in the image so the app can start
# without rebuilding the index on every container restart.
RUN python fetch_trials.py && python embed_trials.py

EXPOSE 8501

CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--server.enableCORS=false"]
