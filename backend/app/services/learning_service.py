import json
import logging
import re
from collections import Counter
from uuid import uuid4

from app import db
from app.core.config import LLM_PROVIDER, OLLAMA_MODEL, OLLAMA_URL
from app.services.llm_provider import OllamaGroundedProvider


logger = logging.getLogger(__name__)


STOP_WORDS = {
    "about", "after", "also", "among", "because", "been", "being", "between",
    "could", "does", "from", "have", "into", "more", "most", "other", "over",
    "same", "such", "than", "that", "their", "there", "these", "they", "this",
    "those", "through", "under", "very", "were", "what", "when", "where", "which",
    "while", "with", "would", "your", "then", "them", "some", "only", "each",
}


def _tokens(text: str) -> list[str]:
    return [word.lower() for word in re.findall(r"[A-Za-z][A-Za-z0-9_-]{2,}", text)]


def _sentences(chunks) -> list[dict]:
    output = []
    for chunk in chunks:
        for sentence in re.split(r"(?<=[.!?])\s+", chunk["content"].strip()):
            sentence = sentence.strip()
            if len(sentence) >= 35:
                output.append({
                    "text": sentence,
                    "section": chunk["section"],
                    "page_number": chunk["page_number"],
                })
    if not output:
        output.extend({
            "text": chunk["content"].strip(),
            "section": chunk["section"],
            "page_number": chunk["page_number"],
        } for chunk in chunks if len(chunk["content"].strip()) >= 35)
    return output


def _save_guide(user_id: str, document_id: str, kind: str, title: str, content: dict) -> dict:
    guide_id = str(uuid4())
    db.create_study_guide(guide_id, user_id, document_id, kind, title, json.dumps(content, ensure_ascii=False))
    return {"id": guide_id, "document_id": document_id, "kind": kind, "title": title, **content}


def index_extracted_document(user_id: str, document_id: str, extracted: dict) -> int:
    segments = []
    structured = extracted.get("structured_content") or {}
    current_section = "Document content"
    for section in structured.get("sections", []):
        text = str(section.get("text", "")).strip()
        if text:
            label = str(section.get("element_type", "content"))
            if any(word in label.lower() for word in ("heading", "title", "section_header")):
                current_section = text[:120]
            segments.append({
                "section": current_section,
                "content": text,
                "page_number": section.get("page_number"),
            })

    if not segments:
        for page in extracted.get("pages", []):
            text = str(page.get("text", "")).strip()
            if text:
                segments.append({
                    "section": f"Page {page.get('page_number', '')}".strip(),
                    "content": text,
                    "page_number": page.get("page_number"),
                })

    for table in structured.get("tables", []):
        rows = table.get("rows", [])
        text = "\n".join(" | ".join(str(cell) for cell in row) for row in rows)
        if text.strip():
            segments.append({
                "section": f"table {table.get('table_id', '')}".strip(),
                "content": text,
                "page_number": table.get("page_number", table.get("slide_number")),
            })

    chunks = []
    for segment in segments:
        text = segment["content"]
        start = 0
        while start < len(text):
            end = min(start + 1000, len(text))
            if end < len(text):
                boundary = text.rfind(" ", start + 700, end)
                if boundary > start:
                    end = boundary
            content = text[start:end].strip()
            if content:
                chunks.append({
                    "ordinal": len(chunks),
                    "section": segment["section"],
                    "content": content,
                    "page_number": segment["page_number"],
                })
            if end >= len(text):
                break
            start = max(start + 1, end - 120)

    db.replace_document_chunks(user_id, document_id, chunks)
    return len(chunks)


def answer_question(user_id: str, question: str, document_ids: list[str] | None = None) -> dict:
    hits = db.search_chunks(user_id, question, document_ids, limit=5)
    if not hits:
        answer = "I couldn't find a relevant passage in your processed documents. Try a more specific question or process another document."
        citations = []
    else:
        best = hits[:3]
        answer = None
        mode = "extractive-grounded"
        if LLM_PROVIDER == "ollama" and OLLAMA_MODEL:
            try:
                answer = OllamaGroundedProvider(OLLAMA_URL, OLLAMA_MODEL).generate(question, best)
                mode = "ollama-grounded"
            except Exception:
                logger.exception("Local model failed; returning source passages instead")
        if answer is None:
            answer = "Here are the passages in your materials that best match your question:\n\n" + "\n\n".join(
                f"{hit['content']}" for hit in best
            )
        citations = [{
            "document_id": hit["document_id"],
            "filename": hit["filename"],
            "section": hit["section"],
            "page_number": hit["page_number"],
            "excerpt": hit["content"][:420],
        } for hit in best]
    db.save_tutor_query(str(uuid4()), user_id, question, json.dumps(citations, ensure_ascii=False))
    return {"answer": answer, "citations": citations, "mode": mode if hits else "no-match"}


def create_summary(user_id: str, document_id: str) -> dict:
    chunks = db.list_document_chunks(user_id, document_id)
    if not chunks:
        raise LookupError("Process this document before creating study materials.")
    sentences = _sentences(chunks)
    frequencies = Counter(
        token for sentence in sentences
        for token in _tokens(sentence["text"])
        if token not in STOP_WORDS
    )
    scored = []
    for position, sentence in enumerate(sentences):
        tokens = [token for token in _tokens(sentence["text"]) if token not in STOP_WORDS]
        score = sum(frequencies[token] for token in tokens) / max(len(tokens), 1)
        score *= 1.0 / (1.0 + position * 0.015)
        scored.append((score, position, sentence))
    selected = sorted(scored, reverse=True, key=lambda item: item[0])[: min(7, len(scored))]
    selected.sort(key=lambda item: item[1])
    summary = [{**item[2], "citation": _citation(document_id, item[2])} for item in selected]
    return _save_guide(user_id, document_id, "summary", "Study summary", {"summary": summary})


def create_questions(user_id: str, document_id: str, marks: list[int] | None = None) -> dict:
    chunks = db.list_document_chunks(user_id, document_id)
    if not chunks:
        raise LookupError("Process this document before creating study materials.")
    marks = [mark for mark in (marks or [2, 5, 10]) if mark in {2, 5, 10}]
    if not marks:
        marks = [2, 5, 10]
    candidates = [chunk for chunk in chunks if len(chunk["content"]) > 50]
    if not candidates:
        raise LookupError("This document does not have enough text for exam prompts.")
    questions = []
    for index, chunk in enumerate(candidates[:12]):
        mark = marks[index % len(marks)]
        section = chunk["section"] or "this topic"
        questions.append({
            "id": str(uuid4()),
            "marks": mark,
            "question": f"Explain the key ideas in {section}.",
            "answer_guide": chunk["content"][:1200],
            "citation": _citation(document_id, chunk),
        })
    return _save_guide(user_id, document_id, "questions", "Exam practice", {"questions": questions})


def create_quiz(user_id: str, document_id: str, count: int = 5) -> dict:
    chunks = db.list_document_chunks(user_id, document_id)
    if not chunks:
        raise LookupError("Process this document before creating study materials.")
    sentences = _sentences(chunks)
    frequencies = Counter(
        token for sentence in sentences
        for token in _tokens(sentence["text"])
        if token not in STOP_WORDS
    )
    concepts = [token for token, _ in frequencies.most_common(30)]
    questions = []
    used_answers = set()
    for sentence in sentences:
        words = _tokens(sentence["text"])
        candidates = [word for word in words if word not in STOP_WORDS and word in frequencies]
        candidates.sort(key=lambda word: frequencies[word], reverse=True)
        answer = next((word for word in candidates if word not in used_answers), None)
        if not answer:
            continue
        used_answers.add(answer)
        options = [answer]
        options.extend(word for word in concepts if word != answer and word not in options)
        options = options[:4]
        if len(options) < 2:
            continue
        cloze = re.sub(re.escape(answer), "_____", sentence["text"], count=1, flags=re.IGNORECASE)
        question = {
            "id": str(uuid4()),
            "prompt": cloze,
            "options": options,
            "answer": answer,
            "citation": _citation(document_id, sentence),
        }
        questions.append(question)
        if len(questions) >= max(1, min(count, 10)):
            break
    if not questions:
        raise LookupError("This document does not have enough text to build a quiz yet.")
    return _save_guide(user_id, document_id, "quiz", "Quick knowledge check", {"questions": questions})


def submit_quiz(user_id: str, guide_id: str, answers: dict[str, str]) -> dict:
    guide = db.get_study_guide(user_id, guide_id)
    if not guide or guide["kind"] != "quiz":
        raise LookupError("Quiz not found.")
    quiz = json.loads(guide["content_json"])
    results = []
    correct = 0
    for question in quiz["questions"]:
        selected = answers.get(question["id"], "")
        is_correct = selected.casefold().strip() == question["answer"].casefold()
        correct += int(is_correct)
        results.append({
            "question_id": question["id"],
            "correct": is_correct,
            "selected_option": selected,
            "answer": question["answer"],
            "citation": question["citation"],
        })
    attempt_id = str(uuid4())
    score = round(correct / len(results) * 100, 1) if results else 0
    db.save_quiz_attempt(attempt_id, user_id, guide_id, score, len(results), json.dumps(answers))
    return {"attempt_id": attempt_id, "score": score, "correct": correct, "total": len(results), "results": results}


def _citation(document_id: str, source: dict) -> dict:
    return {
        "document_id": document_id,
        "section": source.get("section"),
        "page_number": source.get("page_number"),
    }
