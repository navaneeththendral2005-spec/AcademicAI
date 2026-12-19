import json
import logging
import hashlib

from pathlib import Path
from datetime import datetime, timezone
from uuid import UUID

import pymupdf
from fastapi import HTTPException

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption

from app.core.config import (
    UPLOAD_DIR,
    MAX_EXTRACTED_IMAGE_PIXELS,
    MAX_EXTRACTED_IMAGE_BYTES,
    MAX_EXTRACTED_IMAGES_TOTAL_BYTES,
    MAX_PDF_PAGES,
)


logger = logging.getLogger(__name__)

PROCESSED_DIR = UPLOAD_DIR.parent / "processed"

# Reuse the converter instead of loading models for every request.
_converter = None


def get_converter():

    global _converter

    if _converter is None:
        pdf_options = PdfPipelineOptions(do_ocr=True, document_timeout=120)
        _converter = DocumentConverter(
            format_options={
                InputFormat.PDF: PdfFormatOption(pipeline_options=pdf_options)
            }
        )

    return _converter


def extract_pdf_metadata(pdf_path: Path):

    with pymupdf.open(pdf_path) as pdf:

        if pdf.needs_pass:
            raise HTTPException(
                status_code=422,
                detail="Password-protected PDFs are not supported.",
            )

        if pdf.page_count > MAX_PDF_PAGES:
            raise HTTPException(
                status_code=413,
                detail=f"PDF exceeds the maximum of {MAX_PDF_PAGES} pages.",
            )

        metadata = pdf.metadata or {}

        return {
            "title": metadata.get("title"),
            "author": metadata.get("author"),
            "subject": metadata.get("subject"),
            "keywords": metadata.get("keywords"),
            "creator": metadata.get("creator"),
            "producer": metadata.get("producer"),
            "creation_date": metadata.get("creationDate"),
            "modification_date": metadata.get("modDate"),
            "total_pages": pdf.page_count,
            "is_encrypted": pdf.is_encrypted
        }


def _order_text_blocks(page):

    raw_blocks = page.get_text("blocks", sort=False)
    blocks = []

    for raw in raw_blocks:
        if len(raw) < 7 or raw[6] != 0:
            continue

        text = raw[4].strip()
        if not text:
            continue

        blocks.append({
            "bbox": [float(value) for value in raw[:4]],
            "text": text,
            "block_number": int(raw[5]),
            "block_type": int(raw[6]),
        })

    page_width = float(page.rect.width)
    column_candidates = [
        block for block in blocks
        if block["bbox"][2] - block["bbox"][0] <= page_width * 0.75
    ]

    # Find a wide, central horizontal gutter with text on both sides.
    intervals = sorted(
        (block["bbox"][0], block["bbox"][2])
        for block in column_candidates
    )
    merged = []
    for left, right in intervals:
        if merged and left <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], right))
        else:
            merged.append((left, right))

    possible_gutters = []
    for (_, left_end), (right_start, _) in zip(merged, merged[1:]):
        gap = right_start - left_end
        center = (right_start + left_end) / 2
        if gap < page_width * 0.04 or not page_width * 0.32 <= center <= page_width * 0.68:
            continue

        left_count = sum(block["bbox"][2] <= center for block in column_candidates)
        right_count = sum(block["bbox"][0] >= center for block in column_candidates)
        if left_count >= 2 and right_count >= 2:
            possible_gutters.append((gap, center))

    if not possible_gutters:
        return sorted(blocks, key=lambda block: (block["bbox"][1], block["bbox"][0]))

    _, gutter = max(possible_gutters)
    left_blocks = [block for block in blocks if block["bbox"][2] <= gutter]
    right_blocks = [block for block in blocks if block["bbox"][0] >= gutter]
    spanning_blocks = [
        block for block in blocks
        if block not in left_blocks and block not in right_blocks
    ]
    spanning_blocks.sort(key=lambda block: (block["bbox"][1], block["bbox"][0]))

    ordered = []
    band_top = float(page.rect.y0)
    for spanning in spanning_blocks:
        band_bottom = spanning["bbox"][1]
        for column in (left_blocks, right_blocks):
            ordered.extend(sorted(
                (block for block in column if band_top <= block["bbox"][1] < band_bottom),
                key=lambda block: (block["bbox"][1], block["bbox"][0]),
            ))
        ordered.append(spanning)
        band_top = spanning["bbox"][3]

    for column in (left_blocks, right_blocks):
        ordered.extend(sorted(
            (block for block in column if block["bbox"][1] >= band_top),
            key=lambda block: (block["bbox"][1], block["bbox"][0]),
        ))

    return ordered


def extract_page_content(pdf_path: Path, image_output_dir: Path | None = None):

    pages = []
    saved_images = {}
    total_image_bytes = 0

    if image_output_dir is not None:
        image_output_dir.mkdir(parents=True, exist_ok=True)

    with pymupdf.open(pdf_path) as pdf:

        for page_index, page in enumerate(pdf):

            text_blocks = _order_text_blocks(page)
            normalized_text = "\n\n".join(
                block["text"] for block in text_blocks
            )

            page_area = page.rect.width * page.rect.height

            image_information = page.get_image_info(hashes=True, xrefs=True)

            images = []

            for image in image_information:

                width = image.get("width", 0)
                height = image.get("height", 0)
                bbox = image.get("bbox", [])

                if len(bbox) != 4:
                    continue

                image_area = max(
                    0,
                    (bbox[2] - bbox[0]) *
                    (bbox[3] - bbox[1])
                )

                area_ratio = (
                    image_area / page_area
                    if page_area > 0 else 0
                )

                if width <= 0 or height <= 0:
                    classification = "invalid"

                elif width < 32 or height < 32:
                    classification = "small_graphic"

                elif area_ratio >= 0.90:
                    classification = "full_page_image"

                else:
                    classification = "figure_or_graph"

                image_record = {

                    "width": width,
                    "height": height,
                    "bbox": list(bbox),

                    "area_ratio": round(
                        area_ratio,
                        4
                    ),

                    "image_type": classification

                }

                xref = int(image.get("xref", 0) or 0)
                if image_output_dir is not None:
                    if xref <= 0:
                        image_record["extraction_status"] = "unavailable_xref"
                    else:
                        image_record["xref"] = xref
                    if xref > 0 and width * height > MAX_EXTRACTED_IMAGE_PIXELS:
                        image_record["extraction_status"] = "skipped_pixel_limit"
                    elif xref > 0:
                        try:
                            extracted = pdf.extract_image(xref)
                            image_bytes = extracted["image"]
                            digest = hashlib.sha256(image_bytes).hexdigest()
                            relative_path = saved_images.get(digest)

                            if relative_path is None:
                                if len(image_bytes) > MAX_EXTRACTED_IMAGE_BYTES:
                                    image_record["extraction_status"] = "skipped_image_size_limit"
                                elif total_image_bytes + len(image_bytes) > MAX_EXTRACTED_IMAGES_TOTAL_BYTES:
                                    image_record["extraction_status"] = "skipped_document_size_limit"
                                else:
                                    extension = extracted.get("ext", "bin").lower()
                                    if not extension.isalnum():
                                        extension = "bin"
                                    filename = f"{digest}.{extension}"
                                    (image_output_dir / filename).write_bytes(image_bytes)
                                    relative_path = f"images/{filename}"
                                    saved_images[digest] = relative_path
                                    total_image_bytes += len(image_bytes)

                            if relative_path is not None:
                                image_record["sha256"] = digest
                                image_record["file"] = relative_path
                                image_record["extraction_status"] = "extracted"
                        except Exception as error:
                            logger.warning("Unable to extract PDF image xref %s: %s", xref, error)
                            image_record["extraction_status"] = "failed"

                images.append(image_record)

            pages.append({

                "page_number": page_index + 1,

                "text": normalized_text,

                "text_length": len(normalized_text),

                "text_blocks": text_blocks,

                "image_count": len(images),

                "images": images

            })

    return pages


def extract_structured_content(pdf_path: Path):

    converter = get_converter()

    result = converter.convert(
        str(pdf_path)
    )

    document = result.document

    sections = []

    for item, level in document.iterate_items():

        label = str(item.label)

        text = getattr(item, "text", "")

        provenance = getattr(item, "prov", [])

        page_number = None

        if provenance:

            page_number = provenance[0].page_no

        if not text:
            continue

        sections.append({

            "element_type": label,

            "text": text,

            "level": level,

            "page_number": page_number

        })

    tables = []

    for index, table in enumerate(document.tables):

        try:

            dataframe = table.export_to_dataframe(
                doc=document
            )

            tables.append({

                "table_id": index + 1,

                "rows": dataframe.fillna("").values.tolist(),

                "columns": list(dataframe.columns),

                "total_rows": len(dataframe),

                "total_columns": len(dataframe.columns)

            })

        except Exception as error:

            logger.warning(
                "Unable to extract table %s: %s",
                index + 1,
                error
            )

    return {

        "sections": sections,

        "tables": tables,

        "ocr_enabled": True,

        "total_sections": len(sections),

        "total_tables": len(tables),

        "conversion_status": _normalized_conversion_status(result.status)

    }


def _normalized_conversion_status(status) -> str:
    value = getattr(status, "value", status)
    return str(value).rsplit(".", 1)[-1].lower()


def extract_pdf(document_id: str, pdf_path: Path):

    try:
        document_id = str(UUID(document_id))
    except ValueError as error:
        raise ValueError("Document ID must be a UUID.") from error

    if not pdf_path.exists():

        raise FileNotFoundError(
            "Uploaded PDF document was not found."
        )

    logger.info(
        "Starting PDF extraction: %s",
        document_id
    )

    # Step 1: Extract PDF metadata.

    metadata = extract_pdf_metadata(pdf_path)

    output_directory = PROCESSED_DIR / document_id

    output_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    # Step 2: Extract page-wise content.

    pages = extract_page_content(pdf_path, output_directory / "images")

    # Step 3: Extract document structure using Docling.

    structured_content = extract_structured_content(
        pdf_path
    )

    # Step 4: Generate complete document representation.

    extracted_data = {

        "document_id": document_id,

        "document_name": pdf_path.name,

        "document_type": "PDF",

        "processed_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "metadata": metadata,

        "pages": pages,

        "structured_content": structured_content,

        "statistics": {

            "total_pages": len(pages),

            "total_characters": sum(
                page["text_length"]
                for page in pages
            ),

            "total_images": sum(
                page["image_count"]
                for page in pages
            ),

            "total_unique_images": len({
                image["sha256"]
                for page in pages
                for image in page["images"]
                if "sha256" in image
            }),

            "total_sections": structured_content[
                "total_sections"
            ],

            "total_tables": structured_content[
                "total_tables"
            ]

        }

    }

    # Step 5: Save structured JSON.

    json_path = output_directory / "extracted_data.json"

    with open(
        json_path,
        "w",
        encoding="utf-8"
    ) as json_file:

        json.dump(
            extracted_data,
            json_file,
            indent=4,
            ensure_ascii=False
        )

    # Step 6: Save readable Markdown.

    markdown_path = output_directory / "extracted_content.md"

    with open(
        markdown_path,
        "w",
        encoding="utf-8"
    ) as markdown_file:

        markdown_file.write(
            "# Extracted Academic Document\n\n"
        )

        for section in structured_content["sections"]:

            markdown_file.write(
                f"## {section['element_type']}\n\n"
            )

            markdown_file.write(
                f"{section['text']}\n\n"
            )

            if section["page_number"] is not None:

                markdown_file.write(
                    f"*Source page: {section['page_number']}*\n\n"
                )

        for page in extracted_data["pages"]:
            for image in page["images"]:
                if "file" not in image:
                    continue

                markdown_file.write(
                    f"![{image['image_type']} on page {page['page_number']}]"
                    f"({image['file']})\n\n"
                )

        for table in structured_content["tables"]:

            markdown_file.write(
                f"\n### Table {table['table_id']}\n\n"
            )

            markdown_file.write(
                json.dumps(
                    table["rows"],
                    ensure_ascii=False,
                    indent=2
                )
            )

            markdown_file.write("\n\n")

    logger.info(
        "PDF extraction completed: %s",
        document_id
    )

    return {

        "document_id": document_id,

        "status": (
            "processed"
            if structured_content["conversion_status"] == "success"
            else "partial"
        ),

        "metadata": metadata,

        "statistics": extracted_data["statistics"],

        "output_files": {

            "json": str(json_path),

            "markdown": str(markdown_path)

        }

    }
