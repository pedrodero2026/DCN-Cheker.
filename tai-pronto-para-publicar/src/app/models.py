"""Modelo de dados: usuários -> análises -> resultados por questão."""
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import JSON, Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid4())


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(70))
    # Sempre em minúsculas: a unicidade vale para o e-mail normalizado.
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    # Hash Argon2 (nunca a senha em texto).
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    analyses: Mapped[list["Analysis"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )


class Analysis(Base):
    """Uma análise = um documento enviado + o relatório gerado pela IA.

    Só o resultado é guardado; o arquivo enviado não é armazenado.
    """

    __tablename__ = "analyses"
    __table_args__ = (
        CheckConstraint("score >= 0 AND score <= 100", name="ck_analyses_score_range"),
        CheckConstraint("file_ext IN ('PDF', 'DOCX')", name="ck_analyses_file_ext"),
        Index("ix_analyses_user_created", "user_id", "created_at"),
    )

    # UUID: não adivinhável (aparece na URL do relatório).
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    filename: Mapped[str] = mapped_column(String(255))
    file_ext: Mapped[str] = mapped_column(String(5))
    file_size: Mapped[int] = mapped_column(Integer)
    reference: Mapped[str] = mapped_column(String(30), default="medicina")  # curso/DCN usada
    model: Mapped[str] = mapped_column(String(60))
    truncated: Mapped[bool] = mapped_column(Boolean, default=False)
    question_count: Mapped[int] = mapped_column(Integer)
    score: Mapped[int] = mapped_column(Integer)
    summary: Mapped[str] = mapped_column(Text)
    recommendations: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped[User] = relationship(back_populates="analyses")
    questions: Mapped[list["QuestionResult"]] = relationship(
        back_populates="analysis",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="QuestionResult.position",
    )


class QuestionResult(Base):
    """Parecer da IA sobre uma questão do documento."""

    __tablename__ = "question_results"
    __table_args__ = (
        CheckConstraint("status IN ('good', 'partial', 'low')", name="ck_question_results_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer)  # ordem no documento
    label: Mapped[str] = mapped_column(String(20))  # "1", "2a"...
    prompt: Mapped[str] = mapped_column(Text)  # resumo do que a questão cobra
    status: Mapped[str] = mapped_column(String(10))  # good | partial | low
    axis: Mapped[str] = mapped_column(String(30))
    cognitive_level: Mapped[str] = mapped_column(String(20))
    competences: Mapped[list[str]] = mapped_column(JSON, default=list)
    justification: Mapped[str] = mapped_column(Text)
    suggestion: Mapped[str] = mapped_column(Text, default="")

    analysis: Mapped[Analysis] = relationship(back_populates="questions")
