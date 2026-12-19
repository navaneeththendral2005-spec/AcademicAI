import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, ImageFormatOption

from app.core.config import UPLOAD_DIR, MAX_EXTRACTED_IMAGE_PIXELS


logger = logging.getLogger(__name__)
PROCESSED_DIR = UPLOAD_DIR.parent / "processed"
_image_converter = None


def get_image_converter():
    global _image_converter
    if _image_converter is None:
        options = PdfPipelineOptions(do_ocr=True, document_timeout=120)
        _image_converter = DocumentConverter(
            allowed_formats=[InputFormat.IMAGE],
            format_options={
                InputFormat.IMAGE: ImageFormatOption(pipeline_options=options)
            },
        )
    return _image_converter


def extract_image_document(document_id: str, image_path: Path) -> dict:
    document_id = str(UUID(document_id))
    if not image_path.exists():
        raise FileNotFoundError("Uploaded image document was not found.")

    try:
        with Image.open(image_path) as image:
            if image.width * image.height > MAX_EXTRACTED_IMAGE_PIXELS:
                raise HTTPException(
                    status_code=413,
                    detail="Image exceeds the maximum supported pixel count.",
                )
    except HTTPException:
        raise
    except Image.DecompressionBombError as error:
        raise HTTPException(
            status_code=413,
            detail="Image exceeds the maximum supported pixel count.",
        ) from error
    except (UnidentifiedImageError, OSError) as error:
        raise HTTPException(
            status_code=415,
            detail="Image content is invalid or unsupported.",
        ) from error

    converter = get_image_converter()
    result = converter.convert(str(image_path))
    document = result.document

    sections = []
    for item, level in document.iterate_items():
        text = getattr(item, "text", "")
        if not text:
            continue
        provenance = getattr(item, "prov", [])
        page_number = provenance[0].page_no if provenance else 1
        sections.append({
            "element_type": str(item.label),
            "text": text,
            "level": level,
            "page_number": page_number,
        })

    full_text = "\n\n".join(section["text"] for section in sections)
    extracted_data = {
        "document_id": document_id,
        "document_name": image_path.name,
        "document_type": "IMAGE",
        "processed_at": datetime.now(timezone.utc).isoformat(),
        "metadata": {"ocr_enabled": True},
        "pages": [{"page_number": 1, "text": full_text, "text_length": len(full_text)}],
        "structured_content": {
            "sections": sections,
            "tables": [],
            "total_sections": len(sections),
            "total_tables": 0,
        },
        "statistics": {
            "total_pages": 1,
            "total_characters": len(full_text),
            "total_sections": len(sections),
            "total_tables": 0,
        },
        "conversion_status": _conversion_status(result.status),
    }

    output_directory = PROCESSED_DIR / document_id
    output_directory.mkdir(parents=True, exist_ok=True)
    json_path = output_directory / "extracted_data.json"
    markdown_path = output_directory / "extracted_content.md"
    json_path.write_text(json.dumps(extracted_data, indent=2, ensure_ascii=False), encoding="utf-8")

    markdown_lines = ["# OCR Extracted Content", ""]
    for section in sections:
        markdown_lines.extend([f"## {section['element_type']}", "", section["text"], ""])
    markdown_path.write_text("\n".join(markdown_lines), encoding="utf-8")

    logger.info("Image OCR completed: %s", document_id)
    return {
        "document_id": document_id,
        "status": (
            "processed"
            if extracted_data["conversion_status"] == "success"
            else "partial"
        ),
        "statistics": extracted_data["statistics"],
        "output_files": {"json": str(json_path), "markdown": str(markdown_path)},
    }


def _conversion_status(status) -> str:
    value = getattr(status, "value", status)
    return str(value).rsplit(".", 1)[-1].lower()
