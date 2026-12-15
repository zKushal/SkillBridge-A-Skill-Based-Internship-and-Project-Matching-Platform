FROM python:3.12-slim

# INSTALL_ML=false builds a smaller image without PyTorch; matching then uses exact/alias/related-skill logic only.
ARG INSTALL_ML=true
ARG TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    UPLOAD_DIR=/data \
    MODEL_CACHE_DIR=/models \
    HF_HOME=/models/hf

WORKDIR /app
COPY requirements.txt requirements-ml.txt requirements-dev.txt ./
RUN pip install -r requirements-dev.txt \
 && if [ "$INSTALL_ML" = "true" ]; then \
      pip install --index-url "$TORCH_INDEX_URL" torch && pip install -r requirements-ml.txt ; \
    fi

COPY . .
RUN python -m compileall -q app \
 && useradd --create-home --uid 1000 skillbridge \
 && mkdir -p /data /models \
 && chown -R skillbridge:skillbridge /data /models /app \
 && chmod +x /app/docker-entrypoint.sh
# Starts as root only to fix ownership of bind-mounted folders, then runs as "skillbridge" (see docker-entrypoint.sh).
ENTRYPOINT ["/app/docker-entrypoint.sh"]

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4).status == 200 else 1)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
