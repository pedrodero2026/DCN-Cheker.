import pytest
from sqlalchemy import func, select

from app import config, services
from app.database import SessionLocal
from app.models import Analysis, QuestionResult
from app.schemas import RelatorioDCN

from .conftest import cadastrar, docx_bytes, enviar


def _contagens():
    with SessionLocal() as db:
        return (
            db.scalar(select(func.count()).select_from(Analysis)),
            db.scalar(select(func.count()).select_from(QuestionResult)),
        )


# --- acesso ------------------------------------------------------------------------------
def test_todas_as_rotas_exigem_login(client):
    assert enviar(client).status_code == 401
    assert client.get("/api/analyses").status_code == 401
    assert client.get("/api/analyses/qualquer-id").status_code == 401
    assert client.delete("/api/analyses/qualquer-id").status_code == 401


# --- fluxo principal -----------------------------------------------------------------------
def test_analise_e_salva_e_aparece_no_historico(client):
    cadastrar(client)
    r = enviar(client, "Prova 1.docx")
    assert r.status_code == 201, r.text
    rel = r.json()

    assert rel["name"] == "Prova 1.docx"
    assert rel["ext"] == "DOCX"
    assert rel["count"] == 3
    assert [q["number"] for q in rel["questions"]] == ["1", "2", "3"]
    assert 0 <= rel["score"] <= 100
    assert [c["axis"] for c in rel["coverage"]] == ["Atenção à Saúde", "Gestão em Saúde", "Educação em Saúde"]
    assert {q["status"] for q in rel["questions"]} <= {"good", "partial", "low"}
    assert _contagens() == (1, 3)

    historico = client.get("/api/analyses").json()
    assert len(historico) == 1
    assert historico[0]["id"] == rel["id"]
    assert historico[0]["count"] == 3
    # data com fuso explícito, para o navegador converter certo
    assert historico[0]["created_at"].endswith(("Z", "+00:00"))

    de_novo = client.get(f"/api/analyses/{rel['id']}")
    assert de_novo.status_code == 200
    assert de_novo.json() == rel


def test_historico_vem_do_mais_recente_para_o_mais_antigo(client):
    cadastrar(client)
    primeiro = enviar(client, "primeiro.docx").json()
    segundo = enviar(client, "segundo.docx").json()
    ids = [a["id"] for a in client.get("/api/analyses").json()]
    assert ids == [segundo["id"], primeiro["id"]]


def test_excluir_remove_analise_e_questoes(client):
    cadastrar(client)
    rel = enviar(client).json()
    assert client.delete(f"/api/analyses/{rel['id']}").status_code == 204
    assert client.get(f"/api/analyses/{rel['id']}").status_code == 404
    assert client.get("/api/analyses").json() == []
    assert _contagens() == (0, 0)


def test_nome_do_arquivo_e_limpo(client):
    cadastrar(client)
    rel = enviar(client, "C:\\Users\\ana\\Desktop\\prova final.docx").json()
    assert rel["name"] == "prova final.docx"


# --- isolamento entre usuários ----------------------------------------------------------------
def test_usuario_nao_ve_nem_apaga_analise_de_outro(client, outro_client):
    cadastrar(client, email="ana@exemplo.com")
    cadastrar(outro_client, nome="Bruno Lima", email="bruno@exemplo.com")
    rel = enviar(client).json()

    assert outro_client.get("/api/analyses").json() == []
    assert outro_client.get(f"/api/analyses/{rel['id']}").status_code == 404
    assert outro_client.delete(f"/api/analyses/{rel['id']}").status_code == 404
    # continua intacta para a dona
    assert client.get(f"/api/analyses/{rel['id']}").status_code == 200
    assert _contagens() == (1, 3)


# --- validação do upload -----------------------------------------------------------------------
def test_rejeita_extensao_invalida(client):
    cadastrar(client)
    r = enviar(client, "prova.txt", b"abc")
    assert r.status_code == 400
    assert _contagens() == (0, 0)


def test_rejeita_arquivo_vazio(client):
    cadastrar(client)
    r = enviar(client, "vazio.docx", b"")
    assert r.status_code == 422
    assert "vazio" in r.json()["detail"]


def test_rejeita_docx_sem_texto(client):
    cadastrar(client)
    r = enviar(client, "sem-texto.docx", docx_bytes([]))
    assert r.status_code == 422


def test_rejeita_pdf_corrompido(client):
    cadastrar(client)
    assert enviar(client, "x.pdf", b"nao sou um pdf").status_code == 422


def test_rejeita_arquivo_grande(client, monkeypatch):
    cadastrar(client)
    monkeypatch.setattr(config, "MAX_UPLOAD_BYTES", 10)
    assert enviar(client, "a.docx", b"x" * 50).status_code == 413


def test_requisicao_sem_arquivo(client):
    cadastrar(client)
    r = client.post("/api/analyses")
    assert r.status_code == 422
    assert "arquivo" in r.json()["detail"].lower()


def test_documento_longo_e_marcado_como_truncado(client, monkeypatch):
    cadastrar(client)
    monkeypatch.setattr(config, "MAX_DOC_CHARS", 30)
    assert enviar(client).json()["truncated"] is True


# --- limites e falhas da IA ------------------------------------------------------------------------
def test_limite_diario_por_usuario(client, outro_client, monkeypatch):
    monkeypatch.setattr(config, "MAX_ANALYSES_PER_DAY", 1)
    cadastrar(client, email="ana@exemplo.com")
    cadastrar(outro_client, nome="Bruno Lima", email="bruno@exemplo.com")
    assert enviar(client).status_code == 201
    r = enviar(client)
    assert r.status_code == 429
    assert "Limite" in r.json()["detail"]
    assert enviar(outro_client).status_code == 201  # o limite é por usuário


def test_falha_da_ia_nao_salva_nada(client, monkeypatch):
    cadastrar(client)

    def quebra(*_a, **_k):
        raise ValueError("erro interno com detalhes que não devem vazar")

    monkeypatch.setattr("app.routers.analyses.analisar", quebra)
    r = enviar(client)
    assert r.status_code == 502
    assert "detalhes" not in r.text
    assert _contagens() == (0, 0)


def test_ia_nao_configurada_retorna_503(client, monkeypatch):
    from app.analyzer import ConfigError

    cadastrar(client)

    def sem_chave(*_a, **_k):
        raise ConfigError("O serviço de análise não está configurado. Fale com o administrador.")

    monkeypatch.setattr("app.routers.analyses.analisar", sem_chave)
    assert enviar(client).status_code == 503


def test_resposta_da_ia_sem_questoes_e_recusada(client, monkeypatch):
    cadastrar(client)
    vazio = RelatorioDCN(
        resumo_geral="x", pontuacao=10, eixos_cobertos=[], eixos_lacunas=[], recomendacoes=[], questoes=[]
    )
    monkeypatch.setattr("app.routers.analyses.analisar", lambda *_a, **_k: vazio)
    r = enviar(client)
    assert r.status_code == 422
    assert _contagens() == (0, 0)


def test_nota_fora_do_intervalo_e_limitada(client, monkeypatch):
    from app.schemas import QuestaoAnalisada

    cadastrar(client)
    q = QuestaoAnalisada(
        numero="1", resumo="r", eixo="Atenção à Saúde", competencias=["c"], nivel_cognitivo="Aplicar",
        status="Alinhada", justificativa="j", sugestao="",
    )
    rel = RelatorioDCN(
        resumo_geral="x", pontuacao=250, eixos_cobertos=[], eixos_lacunas=[], recomendacoes=[], questoes=[q]
    )
    monkeypatch.setattr("app.routers.analyses.analisar", lambda *_a, **_k: rel)
    assert enviar(client).json()["score"] == 100


# --- regras de normalização e cobertura ------------------------------------------------------------------
@pytest.mark.parametrize(
    "bruto, esperado",
    [
        ("Alinhada", "good"),
        ("alinhada", "good"),
        ("Parcialmente alinhada", "partial"),
        ("Não alinhada", "low"),
        ("NAO ALINHADA", "low"),
        ("qualquer coisa", "partial"),
    ],
)
def test_normaliza_status(bruto, esperado):
    assert services.normalize_status(bruto) == esperado


@pytest.mark.parametrize(
    "bruto, esperado",
    [
        ("Atenção à Saúde", "Atenção à Saúde"),
        ("atencao a saude", "Atenção à Saúde"),
        ("GESTÃO em Saúde", "Gestão em Saúde"),
        ("Educação em Saúde", "Educação em Saúde"),
        ("Não identificado", "Não identificado"),
        ("", "Não identificado"),
    ],
)
def test_normaliza_eixo(bruto, esperado):
    assert services.normalize_axis(bruto) == esperado


def test_nivel_de_cobertura_por_eixo():
    assert services.coverage_level(0, 8) == "low"
    assert services.coverage_level(2, 8) == "partial"  # 25%
    assert services.coverage_level(4, 8) == "good"  # 50%
    assert services.coverage_level(0, 0) == "low"
