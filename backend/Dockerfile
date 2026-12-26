FROM python:3.11-slim
WORKDIR /srv
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt backend/
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.13.0
RUN pip install --no-cache-dir -r backend/requirements.txt && pip check
ENV PYTHONPATH=/srv/backend:/srv HF_HOME=/srv/cache HF_HUB_DISABLE_TELEMETRY=1
COPY data data
COPY backend/app backend/app
COPY scripts scripts
RUN python -m scripts.bootstrap --image
COPY backend/alembic backend/alembic
COPY alembic.ini .
ENV HF_HUB_OFFLINE=1
RUN DATABASE_URL=sqlite:////tmp/benchmark.db DEMO_QUEUE=false python -m scripts.bootstrap --runtime && \
    DATABASE_URL=sqlite:////tmp/benchmark.db python -m scripts.evaluate --size 500 && \
    rm /tmp/benchmark.db
CMD ["sh","scripts/serve.sh"]

