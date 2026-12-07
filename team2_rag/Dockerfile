FROM python:3.12-slim
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    HF_HOME=/tmp/model-cache TORCH_HOME=/tmp/model-cache/torch

COPY team2_rag/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY pyproject.toml README.md ./
COPY team1_data ./team1_data
COPY team2_rag ./team2_rag
COPY contracts ./contracts
COPY data/corpus/processed ./data/corpus/processed
# Retrieval priors (team1_data/retrieval/retrieval_v2.json "expanded_registry") read this at startup.
COPY data/doanh-nghiep-mo-rong/registry/documents.json ./data/doanh-nghiep-mo-rong/registry/documents.json
RUN pip install --no-cache-dir --no-deps . && useradd --create-home rag
USER rag
EXPOSE 8001
HEALTHCHECK --interval=10s --timeout=5s --start-period=600s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8001/internal/v1/ready', timeout=4).close()"
CMD ["python", "-m", "uvicorn", "team2_rag.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8001", "--workers", "1"]
