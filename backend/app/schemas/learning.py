from pydantic import BaseModel, Field


class TutorQuestion(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    document_ids: list[str] | None = Field(default=None, max_length=20)


class QuestionGeneration(BaseModel):
    marks: list[int] = Field(default_factory=lambda: [2, 5, 10], max_length=3)


class QuizGeneration(BaseModel):
    count: int = Field(default=5, ge=1, le=10)


class QuizSubmission(BaseModel):
    answers: dict[str, str]
