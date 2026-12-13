from pathlib import Path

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

# Expected MIME types
ALLOWED_MIME_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png"
}