import json
import logging

from pathlib import Path
from datetime import datetime, timezone

import pymupdf

from docling.document_converter import DocumentConverter

from app.core.config import UPLOAD_DIR


logger = logging.getLogger(__name__)

PROCESSED_DIR = UPLOAD_DIR.parent / "processed"

# Reuse the converter instead of loading models for every request.
_converter = None


def get_converter():

    global _converter

    if _converter is None:
        _converter = DocumentConverter()

    return _converter


def extract_pdf_metadata(pdf_path: Path):

    with pymupdf.open(pdf_path) as pdf:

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

def extract_page_content(pdf_path: Path):

    pages = []

    with pymupdf.open(pdf_path) as pdf:

        for page_index, page in enumerate(pdf):

            page_text = page.get_text(
                "text",
                sort=True
            )

            page_area = page.rect.width * page.rect.height

            image_information = page.get_image_info()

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

                images.append({

                    "width": width,
                    "height": height,
                    "bbox": list(bbox),

                    "area_ratio": round(
                        area_ratio,
                        4
                    ),

                    "image_type": classification

                })

            pages.append({

                "page_number": page_index + 1,

                "text": page_text.strip(),

                "text_length": len(page_text),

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

                "columns": dataframe.columns.tolist(),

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

        "total_sections": len(sections),

        "total_tables": len(tables),

        "conversion_status": str(result.status)

    }


def extract_pdf(document_id: str, pdf_path: Path):

    if not pdf_path.exists():

        raise FileNotFoundError(
            "Uploaded PDF document was not found."
        )

    output_directory = PROCESSED_DIR / document_id

    output_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    logger.info(
        "Starting PDF extraction: %s",
        document_id
    )

    # Step 1: Extract PDF metadata.

    metadata = extract_pdf_metadata(pdf_path)

    # Step 2: Extract page-wise content.

    pages = extract_page_content(pdf_path)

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

        "status": "processed",

        "metadata": metadata,

        "statistics": extracted_data["statistics"],

        "output_files": {

            "json": str(json_path),

            "markdown": str(markdown_path)

        }

    }