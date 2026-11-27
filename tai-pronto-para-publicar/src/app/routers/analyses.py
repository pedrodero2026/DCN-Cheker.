import logging
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import config, services
from ..analyzer import ConfigError, analisar
from ..api_schemas import HistoryItem, ReportOut
from ..database import get_db
from ..dcn_loader import load_dcn_text
from ..deps import current_user
from ..extractor import ExtractionError, extract_text
from ..models import Analysis, User

logger = logging.getLogger("tai")
router = APIRouter(prefix="/api/analyses", tags=["análises"])


def _get_own(db: Session, user: User, analysis_id: str) -> Analysis:
    """Busca só entre as análises do próprio usuário: a de outra pessoa responde 404."""
    analysis = db.scalar(
        select(Analysis)
        .where(Analysis.id == analysis_id, Analysis.user_id == user.id)
        .options(selectinload(Analysis.questions))
    )
    if analysis is None:
        raise HTTPException(status_code=404, detail="Relatório não encontrado.")
    return analysis


@router.post("", status_code=201, response_model=ReportOut)
def create_analysis(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    name = file.filename or "documento"
    if Path(name).suffix.lower() not in config.ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Formato não suportado. Envie um arquivo .pdf ou .docx.")

    if services.daily_limit_reached(db, user):
        raise HTTPException(
            status_code=429,
            detail=f"Limite de {config.MAX_ANALYSES_PER_DAY} análises por dia atingido. Tente novamente amanhã.",
        )

    data = file.file.read(config.MAX_UPLOAD_BYTES + 1)
    if len(data) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail=f"O arquivo ultrapassa o limite de {config.MAX_UPLOAD_MB} MB.")
    if not data:
        raise HTTPException(status_code=422, detail="Este arquivo está vazio. Selecione outro documento.")

    try:
        text = extract_text(name, data)
    except ExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    truncated = len(text) > config.MAX_DOC_CHARS
    text = text[: config.MAX_DOC_CHARS]
    dcn_text, _sources = load_dcn_text()

    db.commit()  # encerra a transação aberta: a chamada à IA pode demorar e não deve prender a conexão
    try:
        result = analisar(dcn_text, text)
    except ConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Falha ao chamar a IA")
        raise HTTPException(status_code=502, detail="Falha ao consultar a IA. Tente novamente em instantes.") from exc

    if not result.questoes:
        raise HTTPException(
            status_code=422,
            detail="Não identifiquei questões neste documento. Confira se o arquivo tem texto e se as questões estão numeradas.",
        )

    analysis = services.save_analysis(
        db, user, name, len(data), result, "mock" if config.MOCK_AI else config.GEMINI_MODEL, truncated
    )
    return services.report(analysis)


@router.get("", response_model=list[HistoryItem])
def list_analyses(
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    rows = db.scalars(
        select(Analysis).where(Analysis.user_id == user.id).order_by(Analysis.created_at.desc()).limit(limit)
    ).all()
    return [services.history_item(a) for a in rows]


@router.get("/{analysis_id}", response_model=ReportOut)
def get_analysis(analysis_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return services.report(_get_own(db, user, analysis_id))


@router.delete("/{analysis_id}", status_code=204)
def delete_analysis(analysis_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    db.delete(_get_own(db, user, analysis_id))
    db.commit()
    return Response(status_code=204)
