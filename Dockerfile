# Applied AI Hub: the hub page and the Ask proxy in one image, for Azure Container Apps.
# Build from the repo root:
#   docker build --platform linux/amd64 -t petra-ai-hub .
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    SITE_DIR=/srv/app/site

WORKDIR /srv/app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app/ app/
COPY site/ site/

RUN useradd --system --uid 10001 hub
USER 10001

EXPOSE 8000
# Container Apps ignores HEALTHCHECK and uses its own probes (see deploy/DEPLOY.md); this is for local runs.
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz')" || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
