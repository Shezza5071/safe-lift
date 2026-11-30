"""Settings for Max, read from environment variables."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("MAX_DATA_DIR", BASE_DIR / "data"))
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "max.db"
KNOWLEDGE_DIR = BASE_DIR / "knowledge"
STATIC_DIR = BASE_DIR / "static"

# Claude settings
MODEL = os.environ.get("MAX_MODEL", "claude-opus-5-5")
REVIEW_EFFORT = os.environ.get("MAX_REVIEW_EFFORT", "high")
CHAT_EFFORT = os.environ.get("MAX_CHAT_EFFORT", "medium")

# Demo mode returns a sample review without calling Claude, and seeds demo logins.
DEMO_MODE = os.environ.get("MAX_DEMO_MODE", "0") == "1"

# Separation of duties: by default a supervisor cannot decide on a review they uploaded.
ALLOW_SELF_APPROVAL = os.environ.get("MAX_ALLOW_SELF_APPROVAL", "0") == "1"

# Session signing key. Must be set in production.
SECRET_KEY = os.environ.get("MAX_SECRET_KEY", "dev-only-change-me")

MAX_FILE_MB = int(os.environ.get("MAX_FILE_MB", "25"))
MAX_FILES_PER_REVIEW = int(os.environ.get("MAX_FILES_PER_REVIEW", "10"))
MIN_REJECTION_COMMENT = 15  # characters

ALLOWED_EXTENSIONS = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".txt": "text/plain",
    ".md": "text/plain",
    ".csv": "text/plain",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
}
