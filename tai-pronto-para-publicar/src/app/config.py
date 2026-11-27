import logging
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

logger = logging.getLogger("tai")

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DCN_DIR = BASE_DIR / "app" / "dcn"
STATIC_DIR = BASE_DIR / "static"
DATA_DIR = BASE_DIR / "data"


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, "1" if default else "0").strip().lower() in {"1", "true", "yes", "sim"}


# --- IA -------------------------------------------------------------------
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
# MOCK_AI=1 permite testar toda a aplicação sem chave de API.
MOCK_AI = _bool("MOCK_AI")

# --- Upload / análise -------------------------------------------------------
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "10"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
MAX_DOC_CHARS = int(os.getenv("MAX_DOC_CHARS", "60000"))
MAX_DCN_CHARS = int(os.getenv("MAX_DCN_CHARS", "120000"))
ALLOWED_EXTENSIONS = {".pdf", ".docx"}
# Limite por usuário nas últimas 24 h (protege o custo da API de IA).
MAX_ANALYSES_PER_DAY = int(os.getenv("MAX_ANALYSES_PER_DAY", "30"))

# --- Banco de dados -----------------------------------------------------------
# Padrão: SQLite em data/app.db. Para PostgreSQL:
#   DATABASE_URL=postgresql+psycopg2://usuario:senha@host:5432/banco
DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{DATA_DIR / 'app.db'}"
# Provedores (Neon, Render, Heroku) entregam "postgres://" ou "postgresql://". Sem o driver explícito,
# o SQLAlchemy 2.x pode escolher o psycopg 3, que não está instalado: força o psycopg2.
for _prefixo in ("postgres://", "postgresql://"):
    if DATABASE_URL.startswith(_prefixo):
        DATABASE_URL = "postgresql+psycopg2://" + DATABASE_URL[len(_prefixo):]
        break

# --- Autenticação ---------------------------------------------------------------
SECRET_KEY = os.getenv("SECRET_KEY", "")
if not SECRET_KEY:
    SECRET_KEY = secrets.token_urlsafe(48)
    logger.warning(
        "SECRET_KEY não definida: usando uma chave temporária. As sessões deixam de valer "
        "a cada reinício. Defina SECRET_KEY no .env."
    )
elif len(SECRET_KEY) < 32:
    logger.warning("SECRET_KEY curta (menos de 32 caracteres). Use uma chave longa e aleatória.")

SESSION_DAYS = int(os.getenv("SESSION_DAYS", "7"))
COOKIE_NAME = "dcn_session"
# Em produção (HTTPS) use COOKIE_SECURE=1.
COOKIE_SECURE = _bool("COOKIE_SECURE")

PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128
LOGIN_MAX_ATTEMPTS = int(os.getenv("LOGIN_MAX_ATTEMPTS", "5"))
LOGIN_WINDOW_SECONDS = int(os.getenv("LOGIN_WINDOW_SECONDS", "900"))
