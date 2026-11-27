from datetime import datetime, timedelta, timezone

import jwt
import pytest
from sqlalchemy import select

from app import config
from app.database import SessionLocal
from app.models import User

from .conftest import SENHA, cadastrar


def test_cadastro_cria_usuario_e_sessao(client):
    r = cadastrar(client, nome="  Ana   Souza ", email="  Ana@Exemplo.COM ")
    assert r.status_code == 201
    corpo = r.json()
    assert corpo["name"] == "Ana Souza"
    assert corpo["email"] == "ana@exemplo.com"
    assert "password" not in corpo and "password_hash" not in corpo

    cookie = r.headers["set-cookie"].lower()
    assert config.COOKIE_NAME in cookie
    assert "httponly" in cookie
    assert "samesite=lax" in cookie

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "ana@exemplo.com"


def test_senha_fica_em_hash_argon2(client):
    cadastrar(client)
    with SessionLocal() as db:
        user = db.scalar(select(User))
        assert user.password_hash.startswith("$argon2")
        assert SENHA not in user.password_hash


def test_email_duplicado_ignora_maiusculas(client, outro_client):
    assert cadastrar(client).status_code == 201
    r = cadastrar(outro_client, nome="Outra Pessoa", email="ANA@exemplo.com")
    assert r.status_code == 409
    assert "e-mail" in r.json()["detail"]


@pytest.mark.parametrize(
    "dados, trecho",
    [
        ({"name": "Ana", "email": "ana@exemplo.com", "password": "curta"}, "senha"),
        ({"name": "Ana", "email": "ana@exemplo.com", "password": "x" * 200}, "senha"),
        ({"name": "Ana", "email": "isso-nao-e-email", "password": SENHA}, "e-mail"),
        ({"name": "A", "email": "ana@exemplo.com", "password": SENHA}, "nome"),
        ({"name": "Ana", "email": "ana@exemplo.com"}, "senha"),
    ],
)
def test_cadastro_valida_campos_em_portugues(client, dados, trecho):
    r = client.post("/api/auth/register", json=dados)
    assert r.status_code == 422
    assert trecho in r.json()["detail"].lower()


def test_login_correto(client, outro_client):
    cadastrar(client)
    r = outro_client.post("/api/auth/login", json={"email": "ANA@exemplo.com", "password": SENHA})
    assert r.status_code == 200
    assert outro_client.get("/api/auth/me").status_code == 200


def test_login_errado_nao_revela_se_o_email_existe(client):
    cadastrar(client)
    senha_errada = client.post("/api/auth/login", json={"email": "ana@exemplo.com", "password": "errada-123"})
    sem_conta = client.post("/api/auth/login", json={"email": "ninguem@exemplo.com", "password": "errada-123"})
    assert senha_errada.status_code == sem_conta.status_code == 401
    assert senha_errada.json() == sem_conta.json()


def test_login_bloqueia_apos_muitas_falhas(client):
    cadastrar(client)
    for _ in range(config.LOGIN_MAX_ATTEMPTS):
        assert client.post("/api/auth/login", json={"email": "ana@exemplo.com", "password": "errada-123"}).status_code == 401
    # mesmo com a senha certa, fica bloqueado durante a janela
    r = client.post("/api/auth/login", json={"email": "ana@exemplo.com", "password": SENHA})
    assert r.status_code == 429


def test_me_exige_login(client):
    assert client.get("/api/auth/me").status_code == 401


def test_logout_encerra_a_sessao(client):
    cadastrar(client)
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_cookie_adulterado_e_recusado(client):
    cadastrar(client)
    client.cookies.set(config.COOKIE_NAME, "isto.nao.e.um.token")
    assert client.get("/api/auth/me").status_code == 401


def test_token_assinado_com_outra_chave_e_recusado(client):
    cadastrar(client)
    falso = jwt.encode(
        {"sub": "1", "exp": datetime.now(timezone.utc) + timedelta(days=1)}, "outra-chave" * 4, algorithm="HS256"
    )
    client.cookies.set(config.COOKIE_NAME, falso)
    assert client.get("/api/auth/me").status_code == 401


def test_token_expirado_e_recusado(client):
    cadastrar(client)
    expirado = jwt.encode(
        {"sub": "1", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)}, config.SECRET_KEY, algorithm="HS256"
    )
    client.cookies.set(config.COOKIE_NAME, expirado)
    assert client.get("/api/auth/me").status_code == 401


def test_token_de_usuario_inexistente_e_recusado(client):
    token = jwt.encode(
        {"sub": "9999", "exp": datetime.now(timezone.utc) + timedelta(days=1)}, config.SECRET_KEY, algorithm="HS256"
    )
    client.cookies.set(config.COOKIE_NAME, token)
    assert client.get("/api/auth/me").status_code == 401
