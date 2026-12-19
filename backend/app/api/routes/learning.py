import json

from fastapi import APIRouter, Depends, HTTPException

from app import db
from app.schemas.learning import QuizGeneration, QuizSubmission, QuestionGeneration, TutorQuestion
from app.services.auth_service import current_user
from app.services.learning_service import (
    answer_question,
    create_questions,
    create_quiz,
    create_summary,
    submit_quiz,
)


router = APIRouter(prefix="/api/v1", tags=["Learning"])


@router.post("/tutor/ask")
def ask_tutor(payload: TutorQuestion, user=Depends(current_user)):
    if payload.document_ids:
        for document_id in payload.document_ids:
            if not db.get_document(user["id"], document_id):
                raise HTTPException(status_code=404, detail="One or more documents were not found.")
    return answer_question(user["id"], payload.question, payload.document_ids)


@router.post("/learning/documents/{document_id}/summary")
def make_summary(document_id: str, user=Depends(current_user)):
    if not db.get_document(user["id"], document_id):
        raise HTTPException(status_code=404, detail="Document not found.")
    try:
        return create_summary(user["id"], document_id)
    except LookupError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/learning/documents/{document_id}/questions")
def make_questions(document_id: str, payload: QuestionGeneration, user=Depends(current_user)):
    if not db.get_document(user["id"], document_id):
        raise HTTPException(status_code=404, detail="Document not found.")
    try:
        return create_questions(user["id"], document_id, payload.marks)
    except LookupError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/learning/documents/{document_id}/quiz")
def make_quiz(document_id: str, payload: QuizGeneration, user=Depends(current_user)):
    if not db.get_document(user["id"], document_id):
        raise HTTPException(status_code=404, detail="Document not found.")
    try:
        quiz = create_quiz(user["id"], document_id, payload.count)
    except LookupError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    for question in quiz["questions"]:
        question.pop("answer", None)
    return quiz


@router.post("/learning/quizzes/{guide_id}/submit")
def submit_quiz_answers(guide_id: str, payload: QuizSubmission, user=Depends(current_user)):
    try:
        return submit_quiz(user["id"], guide_id, payload.answers)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("/learning/overview")
def learning_overview(user=Depends(current_user)):
    documents = [dict(row) for row in db.list_documents(user["id"])[:5]]
    return {"stats": db.learning_stats(user["id"]), "documents": documents}


@router.get("/learning/guides")
def learning_guides(user=Depends(current_user)):
    return db.list_study_guides(user["id"])


@router.get("/learning/guides/{guide_id}")
def learning_guide(guide_id: str, user=Depends(current_user)):
    guide = db.get_study_guide(user["id"], guide_id)
    if not guide:
        raise HTTPException(status_code=404, detail="Study material not found.")
    content = json.loads(guide["content_json"])
    if guide["kind"] == "quiz":
        for question in content.get("questions", []):
            question.pop("answer", None)
    return {"id": guide["id"], "document_id": guide["document_id"], "kind": guide["kind"], "title": guide["title"], **content}
