import os
import tempfile
from io import BytesIO

# A configuração é lida na importação: defina antes de importar o app.
_TMP = tempfile.mkdtemp(prefix="tai-test-")
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP}/test.db"
os.environ["MOCK_AI"] = "1"
os.environ["SECRET_KEY"] = "chave-de-teste-com-mais-de-trinta-e-dois-caracteres"
os.environ["COOKIE_SECURE"] = "0"

import pytest
from docx import Document
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app
from app.security import login_limiter

QUESTOES = [
    "1) Paciente de 58 anos com dor torácica chega à UBS. Qual a conduta inicial?",
    "2) Cite a fórmula do cálculo de dose pediátrica.",
    "3) Descreva o papel do gestor municipal no SUS.",
]
SENHA = "senha-forte-123"


@pytest.fixture(autouse=True)
def banco_limpo():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    login_limiter.clear()
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def outro_client():
    """Segundo navegador (cookies separados), para testar isolamento entre usuários."""
    with TestClient(app) as c:
        yield c


def docx_bytes(questoes=QUESTOES) -> bytes:
    doc = Document()
    for q in questoes:
        doc.add_paragraph(q)
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def cadastrar(client, nome="Ana Souza", email="ana@exemplo.com", senha=SENHA):
    return client.post("/api/auth/register", json={"name": nome, "email": email, "password": senha})


def enviar(client, nome="prova.docx", conteudo=None):
    conteudo = docx_bytes() if conteudo is None else conteudo
    return client.post("/api/analyses", files={"file": (nome, conteudo)})
