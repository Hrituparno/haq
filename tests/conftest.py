import os

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.pop("OLLAMA_MODEL", None)
os.environ["RATE_LIMIT"] = "off"
