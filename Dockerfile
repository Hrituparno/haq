FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web .
RUN npx next build

FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml ./
COPY haq haq
RUN pip install --no-cache-dir -e .
COPY evals evals
COPY --from=web /web/out web/out
RUN useradd --system haq && mkdir /data && chown haq /data
USER haq
ENV DATABASE_URL=sqlite:////data/haq.db
CMD ["sh", "-c", "uvicorn haq.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
