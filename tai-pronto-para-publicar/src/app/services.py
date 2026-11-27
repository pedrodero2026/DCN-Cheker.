"""Regras de negócio: salva o relatório da IA no banco e o serializa para o front."""
import re
import unicodedata
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import config
from .models import Analysis, QuestionResult, User, utcnow
from .schemas import RelatorioDCN

AXES = ("Atenção à Saúde", "Gestão em Saúde", "Educação em Saúde")
UNKNOWN_AXIS = "Não identificado"
LEVELS = ("Lembrar", "Compreender", "Aplicar", "Analisar", "Avaliar", "Criar")


def _fold(text: str) -> str:
    """minúsculas e sem acentos, para comparar textos vindos da IA."""
    decomposed = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower().strip()


def normalize_axis(raw: str) -> str:
    folded = _fold(raw)
    for axis, key in zip(AXES, ("atencao", "gestao", "educacao")):
        if key in folded:
            return axis
    return UNKNOWN_AXIS


def normalize_status(raw: str) -> str:
    folded = _fold(raw)
    if folded.startswith("nao"):
        return "low"
    if folded.startswith("parcial"):
        return "partial"
    if folded.startswith("alinhad"):
        return "good"
    return "partial"


def normalize_level(raw: str) -> str:
    folded = _fold(raw)
    for level in LEVELS:
        if _fold(level) in folded:
            return level
    return "Não informado"


def coverage_level(count: int, total: int) -> str:
    """Eixo sem questões = não contemplado; menos de 30% das questões = pouco contemplado."""
    if count == 0 or total == 0:
        return "low"
    return "good" if count / total >= 0.3 else "partial"


def _clip(text: str | None, size: int) -> str:
    return (text or "").strip()[:size]


def _clean_filename(name: str) -> str:
    base = re.split(r"[\\/]", name or "")[-1]
    base = "".join(c for c in base if c.isprintable()).strip()
    return base[:255] or "documento"


def as_utc(value: datetime) -> datetime:
    """O SQLite devolve datas sem fuso; todas foram gravadas em UTC."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


# --- limite diário -----------------------------------------------------------------
def daily_limit_reached(db: Session, user: User) -> bool:
    since = utcnow() - timedelta(hours=24)
    used = db.scalar(
        select(func.count()).select_from(Analysis).where(Analysis.user_id == user.id, Analysis.created_at >= since)
    )
    return (used or 0) >= config.MAX_ANALYSES_PER_DAY


# --- gravação -------------------------------------------------------------------------
def save_analysis(
    db: Session, user: User, filename: str, size: int, report: RelatorioDCN, model: str, truncated: bool
) -> Analysis:
    filename = _clean_filename(filename)
    ext = filename.rsplit(".", 1)[-1].upper() if "." in filename else ""

    analysis = Analysis(
        user_id=user.id,
        filename=filename,
        file_ext=ext,
        file_size=size,
        model=_clip(model, 60),
        truncated=truncated,
        question_count=len(report.questoes),
        score=max(0, min(100, int(round(report.pontuacao)))),
        summary=_clip(report.resumo_geral, 4000),
        recommendations=[_clip(r, 500) for r in report.recomendacoes if r.strip()][:10],
    )
    for position, q in enumerate(report.questoes, start=1):
        analysis.questions.append(
            QuestionResult(
                position=position,
                label=_clip(q.numero, 20) or str(position),
                prompt=_clip(q.resumo, 1000),
                status=normalize_status(q.status),
                axis=normalize_axis(q.eixo),
                cognitive_level=normalize_level(q.nivel_cognitivo),
                competences=[_clip(c, 120) for c in q.competencias if c.strip()][:8],
                justification=_clip(q.justificativa, 2000),
                suggestion=_clip(q.sugestao, 1500),
            )
        )
    db.add(analysis)
    db.commit()
    return analysis


# --- leitura (formato que o front consome) -----------------------------------------------
def history_item(a: Analysis) -> dict:
    return {
        "id": a.id,
        "name": a.filename,
        "ext": a.file_ext,
        "created_at": as_utc(a.created_at),
        "count": a.question_count,
        "score": a.score,
    }


def report(a: Analysis) -> dict:
    total = len(a.questions)
    coverage = []
    for axis in AXES:
        count = sum(1 for q in a.questions if q.axis == axis)
        coverage.append({"axis": axis, "count": count, "level": coverage_level(count, total)})
    unassigned = sum(1 for q in a.questions if q.axis not in AXES)

    return {
        **history_item(a),
        "summary": a.summary,
        "recommendations": list(a.recommendations or []),
        "truncated": a.truncated,
        "reference": a.reference,
        "coverage": coverage,
        "unassigned": unassigned,
        "questions": [
            {
                "number": q.label,
                "status": q.status,
                "prompt": q.prompt,
                "axis": q.axis,
                "level": q.cognitive_level,
                "competences": "; ".join(q.competences or []) or "Nenhuma identificada",
                "reason": q.justification,
                "suggestion": q.suggestion or "",
            }
            for q in a.questions
        ],
    }
