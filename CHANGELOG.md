# Development Changelog

All notable development updates will be documented here.

## [Unreleased]

### Added
- Added account registration, password hashing, expiring sessions, and per-user document access.
- Added SQLite persistence for users, documents, searchable chunks, study materials, tutor questions, and quiz attempts.
- Added full-text document retrieval with cited passages and an optional local-only Ollama answer provider.
- Added saved study summaries, mark-based exam prompts, cloze quizzes, quiz grading, and learning statistics.
- Added a responsive frontend for the library, grounded study assistant, study tools, and progress overview.
- Added a document upload API for PDF, DOCX, PPTX, JPEG and PNG files.
- Added extraction for DOCX headings, paragraphs and tables, and for PPTX slide text and tables.
- Added Docling OCR processing for uploaded JPEG and PNG documents.
- Preserved interleaved paragraph/table order in DOCX and shape/table order in PPTX output.
- Added page-count and conversion-time limits, and return partial status when Docling does not complete successfully.
- Added extension, signature and Office archive safety checks for uploads.
- Added chunked upload storage with size limits, SHA-256 metadata and UTC timestamps.
- Added PDF metadata, page text, image classification and Docling structure extraction, with JSON and Markdown output.
- Registered document routes with the FastAPI application.

### Security
- Restricted extraction document IDs to UUIDs before constructing upload paths.
- Ignored Python bytecode, local environment files, uploads and generated extraction output.
- Reject oversized multipart uploads before performing Office ZIP inspection, while retaining the streaming write limit.
- Close upload streams on validation failures as well as successful or interrupted writes.

### Improved
- Reworked the README into a practical setup, configuration, API, testing, and limitations guide.
- Increased frontend typography throughout the workspace for improved readability.
- Added page text block coordinates and a conservative two-column reading order to PDF extraction.
- Explicitly enabled Docling OCR in the PDF pipeline.
- Extracted and SHA-256 deduplicated embedded PDF images with per-image and per-document limits; linked saved images from Markdown output.
- Made page character counts match the normalized text saved in the result.
- Declared `aiofiles`, which is used by the upload service, as a backend dependency.
- Added automated tests for upload validation/storage, PDF layout and output handling, Office text/table extraction, OCR output normalization and route dispatch.
- Added tests for authentication, database ownership boundaries, FTS retrieval, quiz grading, and local model configuration.
