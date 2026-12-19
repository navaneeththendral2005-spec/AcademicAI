# Academic Intelligence Platform

### AI-Powered Academic Intelligence & Examination Preparation System

**Status:** Under Active Development 🚧

## 1. Introduction

Academic Intelligence Platform is an AI-powered learning and examination preparation system designed to simplify the way students understand, study and revise academic materials.

The platform allows students to upload academic documents, including PDF files, Word documents, PowerPoint presentations and scanned materials.

Using advanced Artificial Intelligence, Retrieval-Augmented Generation (RAG), Agentic AI and Knowledge Graphs, the system aims to transform uploaded academic materials into structured learning resources.

Our objective is to develop an intelligent academic assistant that helps students understand complex concepts, prepare for examinations and improve their learning efficiency.

## 2. Problem Statement

Students often spend considerable time manually reading lengthy academic materials, preparing notes, identifying important topics and creating examination questions.

Traditional document-reading tools provide limited assistance in understanding and organizing large volumes of academic content.

There is a need for an intelligent system that can analyze academic documents, understand their contextual relationships and generate personalized learning resources.

## 3. Proposed Solution

The proposed platform aims to provide an integrated AI-powered academic assistant capable of:

- Analyzing uploaded academic documents.
- Generating comprehensive summaries.
- Extracting important concepts, definitions and formulas.
- Generating examination-oriented questions.
- Providing context-aware answers through RAG.
- Creating interactive quizzes.
- Identifying knowledge gaps.
- Recommending personalized study plans.

## 4. Proposed Features

| Module | Description |
|---|---|
| Document Intelligence | Extract and understand academic documents. |
| Intelligent Summarization | Generate comprehensive chapter-wise and topic-wise summaries. |
| Question Generation | Generate examination-oriented questions and answers. |
| AI Academic Tutor | Provide context-aware responses using RAG. |
| Quiz Generation | Generate interactive assessments from uploaded materials. |
| Knowledge Graph | Establish relationships between concepts across documents. |
| Agentic AI | Coordinate specialized AI agents for academic tasks. |
| Learning Analytics | Track student performance and learning progress. |
| Personalized Study Planner | Recommend study schedules based on student requirements. |

## 5. Proposed Technology Stack

**Backend**
- Python 3.13
- FastAPI
- SQLAlchemy
- Pydantic

**Document Processing**
- Docling
- PyMuPDF
- python-docx
- python-pptx
- Docling OCR pipeline

**Artificial Intelligence**
- SQLite full-text retrieval for local grounded question answering
- Optional local Ollama model for answer synthesis
- Future: embeddings, vector search, and agent orchestration

**Databases**
- PostgreSQL
- Qdrant
- Neo4j

**Frontend**
- React.js
- Modern CSS

**Development & Deployment**
- Git
- GitHub
- Docker

*Note: The technology stack is provisional and may evolve during development.*

## 6. Proposed System Architecture

The platform is planned around the following major components:

1. Document Ingestion and Processing Engine
2. Document Intelligence and Structural Analysis
3. Embedding and Vector Retrieval Engine
4. Hierarchical Retrieval-Augmented Generation
5. Knowledge Graph Integration
6. Agentic AI Orchestration
7. Academic Content Generation Engine
8. Student Learning and Analytics System

## 7. Development Roadmap

| Phase | Description | Status |
|---|---|---|
| Phase 1 | Document Intelligence Engine | In Progress |
| Phase 2 | Advanced RAG Engine | Planned |
| Phase 3 | Agentic Academic Intelligence | Planned |
| Phase 4 | Knowledge Graphs and Learning Analytics | Planned |
| Phase 5 | Frontend Development and Integration | Planned |
| Phase 6 | Testing, Optimization and Deployment | Planned |

## 8. Project Objectives

- Reduce the time required for academic preparation.
- Improve accessibility to complex academic concepts.
- Automate academic summarization and question generation.
- Provide evidence-grounded AI responses.
- Enable personalized examination preparation.
- Explore advanced RAG and Agentic AI architectures.

## 9. Current Development Status

The local MVP includes a responsive study workspace, cookie-based accounts, per-user document libraries, SQLite persistence, and study progress. The FastAPI document upload endpoint at `POST /api/v1/documents/upload` accepts PDF, DOCX, PPTX, JPEG and PNG files, validates signatures and Office archive limits, and stores accepted files under `backend/uploads/`.

PDF, DOCX, PPTX, JPEG and PNG uploads can be processed through `POST /api/v1/documents/{document_id}/extract`. PDF extraction records metadata, page text blocks and coordinates, image objects, structured sections and tables. Embedded PDF images are deduplicated and linked from Markdown. DOCX extraction preserves headings, paragraphs and tables in source order; PPTX extraction preserves slide content and table order. JPEG and PNG extraction uses Docling OCR. JSON and Markdown outputs are written under `backend/processed/{document_id}/`.

The study assistant searches only the signed-in user's processed documents with SQLite FTS5/BM25 and returns the matching source passages. An optional Ollama adapter can synthesize answers locally; the default mode makes no model or cloud calls. Study summaries, exam prompts, and cloze quizzes are saved per user. Quiz attempts contribute to the learning overview.

To run the app, install `backend/requirements.txt` in a Python 3.13 environment, then from `backend` run `uvicorn app.main:app --reload`. Open `http://127.0.0.1:8000/`. The app creates a SQLite database at `backend/data/academicai.sqlite3`; set `ACADEMICAI_DB_PATH` to change it. To enable local answer synthesis, set `ACADEMICAI_LLM_PROVIDER=ollama` and `ACADEMICAI_OLLAMA_MODEL` to a model installed in Ollama. The adapter only accepts a local Ollama endpoint. Set `ACADEMICAI_COOKIE_SECURE=true` when serving over HTTPS.

Run backend tests from `backend` with `python -m unittest discover -s tests -v`. The frontend is plain HTML, CSS, and JavaScript served by FastAPI, so it has no separate Node build step. Uploads, generated extraction output, and the local database are excluded from Git.

This is a local-first MVP, not a production deployment. It uses SQLite rather than PostgreSQL, does not include password reset or email verification, and still needs OCR/table quality evaluation on representative academic documents. DOCX/PPTX embedded images and semantic image descriptions are not extracted. Study guide generation is extractive and heuristic; it does not yet produce LLM-generated summaries or assessments.

## 10. Project Development

This repository is maintained throughout the development lifecycle.

Regular updates, implementation milestones, architectural improvements and technical documentation will be tracked using Git and GitHub.

---

**Academic Intelligence Platform**

*Transforming Academic Materials into Intelligent Learning Experiences.*

**Note:** This README is a temporary project overview. It will be replaced with comprehensive technical documentation upon project completion.
