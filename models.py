"""Cấu trúc đầu ra của hai nhiệm vụ và quy tắc kiểm tra bộ câu hỏi."""
from dataclasses import dataclass
import re
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Letter = Literal["A", "B", "C", "D"]
Difficulty = Literal["Cơ bản", "Trung bình", "Nâng cao"]
LETTERS = ("A", "B", "C", "D")
COUNTS = (5, 10, 15, 20)
LEVELS = ("Cơ bản", "Trung bình", "Nâng cao")


class Term(BaseModel):
    name: Text
    meaning: Text


class Topic(BaseModel):
    name: Text
    points: list[Text]


class Analysis(BaseModel):
    title: Text
    summary: Text
    key_points: list[Text]
    terms: list[Term]
    topics: list[Topic]


class ChoiceQuestion(BaseModel):
    prompt: Text
    options: Annotated[list[Text], Field(min_length=4, max_length=4)]
    answer: Letter
    explanation: Text = Field(description="Hai câu ngắn. Nêu lý do đúng và thêm ví dụ hoặc điểm phân biệt.")
    evidence: Text
    difficulty: Difficulty

    @field_validator("options", mode="before")
    @classmethod
    def remove_option_labels(cls, options):
        if not isinstance(options, list) or len(options) != len(LETTERS):
            return options
        if not all(isinstance(option, str) for option in options):
            return options
        return [
            re.sub(rf"^\s*{letter}[.):]\s+", "", option, count=1, flags=re.IGNORECASE)
            for letter, option in zip(LETTERS, options)
        ]


class Quiz(BaseModel):
    multiple_choice: list[ChoiceQuestion]


@dataclass(frozen=True)
class QuizSettings:
    count: int
    difficulty: str

    def __post_init__(self):
        if self.count not in COUNTS or self.difficulty not in LEVELS:
            raise ValueError("Thiết lập ôn tập không hợp lệ.")

