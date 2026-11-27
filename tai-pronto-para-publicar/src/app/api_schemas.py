"""Entrada e saída da API (o que o front envia e recebe)."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator

from . import config


class RegisterIn(BaseModel):
    name: str
    email: EmailStr
    password: str

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        value = " ".join(value.split())
        if not 2 <= len(value) <= 70:
            raise ValueError("Informe seu nome (de 2 a 70 caracteres).")
        return value

    @field_validator("email", mode="before")
    @classmethod
    def _strip_email(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("email")
    @classmethod
    def _lower_email(cls, value: str) -> str:
        return value.lower()

    @field_validator("password")
    @classmethod
    def _password(cls, value: str) -> str:
        if not config.PASSWORD_MIN_LENGTH <= len(value) <= config.PASSWORD_MAX_LENGTH:
            raise ValueError(
                f"A senha deve ter de {config.PASSWORD_MIN_LENGTH} a {config.PASSWORD_MAX_LENGTH} caracteres."
            )
        return value


class LoginIn(BaseModel):
    # Sem regra de tamanho/formato aqui: qualquer erro vira "e-mail ou senha incorretos".
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return value.strip().lower()[:254]

    @field_validator("password")
    @classmethod
    def _password(cls, value: str) -> str:
        return value[: config.PASSWORD_MAX_LENGTH]


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str


class HistoryItem(BaseModel):
    id: str
    name: str
    ext: str
    created_at: datetime
    count: int
    score: int


class QuestionOut(BaseModel):
    number: str
    status: str  # good | partial | low
    prompt: str
    axis: str
    level: str
    competences: str
    reason: str
    suggestion: str


class CoverageOut(BaseModel):
    axis: str
    count: int
    level: str  # good | partial | low


class ReportOut(HistoryItem):
    summary: str
    recommendations: list[str]
    truncated: bool
    reference: str
    coverage: list[CoverageOut]
    unassigned: int
    questions: list[QuestionOut]
