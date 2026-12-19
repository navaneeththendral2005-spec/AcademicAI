from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parents[2]

UPLOAD_DIR = BASE_DIR / "uploads"

MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 MB

CHUNK_SIZE = 1024 * 1024

ALLOWED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".pptx",
    ".jpg",
    ".jpeg",
    ".png"
}

# ZIP archive security limits
MAX_ARCHIVE_ENTRIES = 2000

MAX_UNCOMPRESSED_SIZE = 100 * 1024 * 1024

MAX_COMPRESSION_RATIO = 100

# Bounds for extracted raster images
MAX_EXTRACTED_IMAGE_PIXELS = 25_000_000
MAX_EXTRACTED_IMAGE_BYTES = 25 * 1024 * 1024
MAX_EXTRACTED_IMAGES_TOTAL_BYTES = 200 * 1024 * 1024
MAX_PDF_PAGES = 500

DATABASE_PATH = Path(os.getenv("ACADEMICAI_DB_PATH", BASE_DIR / "data" / "academicai.sqlite3"))
FRONTEND_DIR = BASE_DIR.parent / "frontend"
SESSION_COOKIE = "academicai_session"
SESSION_TTL_SECONDS = 7 * 24 * 60 * 60
COOKIE_SECURE = os.getenv("ACADEMICAI_COOKIE_SECURE", "false").lower() == "true"
LLM_PROVIDER = os.getenv("ACADEMICAI_LLM_PROVIDER", "extractive").lower()
OLLAMA_URL = os.getenv("ACADEMICAI_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("ACADEMICAI_OLLAMA_MODEL", "")

# Expected MIME types
ALLOWED_MIME_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png"
}
