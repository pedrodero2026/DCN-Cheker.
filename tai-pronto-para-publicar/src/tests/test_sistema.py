def test_saude_verifica_o_banco(client):
    r = client.get("/api/saude")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_api_nao_e_guardada_em_cache(client):
    assert client.get("/api/saude").headers["cache-control"] == "no-store"


def test_rota_api_inexistente_retorna_json_404(client):
    r = client.get("/api/nao-existe")
    assert r.status_code == 404
    assert "detail" in r.json()


def test_front_e_servido_na_raiz(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "Verificador de DCNs" in r.text
    assert client.get("/styles.css").status_code == 200
    assert client.get("/app.js").status_code == 200
