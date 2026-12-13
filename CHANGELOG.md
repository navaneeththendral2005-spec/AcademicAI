# Development Changelog

All notable development updates will be documented here.

## [Unreleased]

### Added
- Added a document upload API for PDF, DOCX, PPTX, JPEG and PNG files.
- Added extension, signature and Office archive safety checks for uploads.
- Added chunked upload storage with size limits, SHA-256 metadata and UTC timestamps.
- Added PDF metadata, page text, image classification and Docling structure extraction, with JSON and Markdown output.
- Registered document routes with the FastAPI application.

### Security
- Restricted extraction document IDs to UUIDs before constructing upload paths.
- Ignored Python bytecode, local environment files, uploads and generated extraction output.
