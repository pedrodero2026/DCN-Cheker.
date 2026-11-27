import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from . import config
from .database import engine, init_db
from .routers import analyses, auth

logging.basicConfig(level=logging.INFO)

FIELD_MESSAGES = {
    "name": "Informe seu nome (de 2 a 70 caracteres).",
    "email": "Informe um e-mail válido.",
    "password": "Informe uma senha válida.",
    "file": "Envie um arquivo PDF ou DOCX.",
}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Verificador de alinhamento às DCNs de Medicina", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, exc: RequestValidationError):
    """Devolve uma única mensagem em português, sem expor detalhes internos."""
    errors = exc.errors()
    first = errors[0] if errors else {}
    message = first.get("msg", "")
    if message.startswith("Value error, "):  # mensagens escritas por nós em api_schemas.py
        detail = message[len("Value error, "):]
    else:
        loc = first.get("loc") or ()
        detail = FIELD_MESSAGES.get(loc[-1] if loc else "", "Dados inválidos. Confira os campos e tente novamente.")
    return JSONResponse(status_code=422, content={"detail": detail})


@app.middleware("http")
async def no_store_for_api(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"  # respostas da API são privadas
    return response


@app.get("/api/saude", tags=["sistema"])
def saude():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok"}


app.include_router(auth.router)
app.include_router(analyses.router)

# O front (HTML/CSS/JS) é servido pela própria aplicação. Fica por último: as rotas /api têm prioridade.
app.mount("/", StaticFiles(directory=config.STATIC_DIR, html=True), name="front")
