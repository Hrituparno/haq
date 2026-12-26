import os
from datetime import datetime
from zoneinfo import ZoneInfo

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.pop("OLLAMA_MODEL", None)
os.environ["RATE_LIMIT"] = "off"

DAY = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%d-%m-%Y")  # today, the way bank messages write it
