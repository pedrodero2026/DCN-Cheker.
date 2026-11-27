import sys
from io import BytesIO
from pathlib import Path

from docx import Document
from playwright.sync_api import sync_playwright

# Uso: com o servidor rodando (MOCK_AI=1), execute: python e2e.py [endereço]
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
OUT = Path("e2e_prints")
OUT.mkdir(exist_ok=True)  # prints do teste ficam aqui

# documento de prova com 5 questões
doc = Document()
for q in [
    "1) Paciente de 58 anos com dor torácica chega à UBS. Qual a conduta inicial?",
    "2) Cite a fórmula do cálculo de dose pediátrica.",
    "3) Descreva o papel do gestor municipal no SUS.",
    "4) Explique o ciclo de Krebs.",
    "5) Elabore um plano de cuidado para um idoso hipertenso.",
]:
    doc.add_paragraph(q)
docx_path = OUT / "Prova de Clinica Medica.docx"
doc.save(docx_path)

problems = []
def check(cond, msg):
    print(("  ok   " if cond else "  FALHOU ") + msg)
    if not cond:
        problems.append(msg)

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    console_errors = []
    page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: console_errors.append(str(e)))

    print("1. abrir sem sessão")
    page.goto(BASE)
    page.wait_for_selector(".auth-card")
    check(page.locator(".auth-card").count() == 1 and page.locator(".upload-zone").count() == 0, "mostra a tela de login")
    check(page.locator("text=Explorar versão demonstrativa").count() == 0, "botão de demonstração removido")

    print("2. cadastro")
    page.click("button[role=tab]:has-text('Criar conta')")
    page.fill("#register-name", "Ana Souza")
    page.fill("#register-email", "ana@exemplo.com")
    page.fill("#register-password", "senha-forte-123")
    page.fill("#register-confirm", "outra-senha-123")
    page.click("#register-form button[type=submit]")
    page.locator("#toast", has_text="não coincidem").wait_for(timeout=5000)
    check(True, "avisa que as senhas não coincidem")
    page.fill("#register-confirm", "senha-forte-123")
    page.click("#register-form button[type=submit]")
    page.wait_for_selector(".upload-zone")
    check("Ana Souza" in page.inner_text(".profile"), "mostra o nome no cabeçalho")
    page.screenshot(path=str(OUT / "1-enviar.png"))

    print("3. sessão persiste ao recarregar")
    page.reload()
    page.wait_for_selector(".upload-zone")
    check("Ana Souza" in page.inner_text(".profile"), "continua logado após recarregar")

    print("4. enviar e analisar")
    page.set_input_files("#document-file", str(docx_path))
    page.wait_for_selector(".selected-file")
    check("pronto para análise" in page.inner_text(".selected-file"), "arquivo selecionado")
    page.click("button[data-action=analyze]")
    page.wait_for_selector(".score-card", timeout=30000)
    check("#relatorio/" in page.url, "abre a tela do relatório")
    check("Prova de Clinica Medica.docx" in page.inner_text("h1"), "título com o nome do arquivo")
    check(page.locator(".question-card").count() == 5, "5 questões no relatório")
    check(page.locator(".coverage-row").count() == 3, "3 eixos na cobertura")
    check("Todas as questões" in page.inner_text(".coverage-foot") or "questão" in page.inner_text(".coverage-foot"), "rodapé de cobertura")
    page.screenshot(path=str(OUT / "2-relatorio.png"), full_page=True)

    print("5. filtro por status")
    page.click("button[data-filter=low]")
    check(page.locator(".question-card").count() == 0 and "Não há questões" in page.inner_text(".questions-list"), "filtro 'Não alinhada' sem itens mostra aviso")
    page.click("button[data-filter=partial]")
    check(page.locator(".question-card").count() == 5, "filtro 'Parcialmente alinhada' mostra 5")

    print("6. histórico")
    page.click("a.nav-link:has-text('Meu histórico')")
    page.wait_for_selector(".history-table")
    check(page.locator(".history-table tbody tr").count() == 1, "1 linha no histórico")
    check("Prova de Clinica Medica.docx" in page.inner_text(".history-table"), "nome do arquivo na linha")
    check("1 análise no total" in page.inner_text(".history-total"), "contador no singular")
    page.screenshot(path=str(OUT / "3-historico.png"))

    print("7. reabrir relatório pelo histórico (vem do banco)")
    page.click("a:has-text('Ver relatório')")
    page.wait_for_selector(".score-card")
    check(page.locator(".question-card").count() == 5, "relatório salvo reabre completo")

    print("8. relatório inexistente")
    page.goto(BASE + "/#relatorio/00000000-0000-0000-0000-000000000000")
    page.wait_for_selector("text=Relatório não encontrado")
    check(True, "mostra 'Relatório não encontrado'")

    print("9. excluir")
    page.goto(BASE + "/#historico")
    page.wait_for_selector(".history-table")
    page.click("button[data-action=ask-delete]")
    page.wait_for_selector(".modal")
    page.screenshot(path=str(OUT / "4-excluir.png"))
    page.click("button[data-action=confirm-delete]")
    page.wait_for_selector("text=Nenhum documento analisado")
    check(True, "histórico vazio após excluir")

    print("10. sair e entrar")
    page.click("button[data-action=logout]")
    page.wait_for_selector(".auth-card")
    check(page.url.endswith("#entrar"), "volta para a tela de login")
    page.goto(BASE + "/#historico")
    page.wait_for_selector(".auth-card")
    check(page.url.endswith("#entrar"), "histórico bloqueado sem sessão")
    page.fill("#login-email", "ana@exemplo.com")
    page.fill("#login-password", "senha-errada-123")
    page.click("#login-form button[type=submit]")
    page.locator("#toast", has_text="incorretos").wait_for(timeout=5000)
    check(True, "senha errada mostra erro")
    page.fill("#login-password", "senha-forte-123")
    page.click("#login-form button[type=submit]")
    page.wait_for_selector(".upload-zone")
    check(True, "login com a senha certa")

    print("11. formatos inválidos")
    bad = OUT / "foto.png"
    bad.write_bytes(b"\x89PNG")
    page.set_input_files("#document-file", str(bad))
    page.locator("#toast", has_text="Formato inválido").wait_for(timeout=5000)
    check(True, "recusa arquivo que não é PDF/DOCX")

    print("12. celular")
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(BASE + "/#historico")
    page.wait_for_selector(".empty-state")
    page.screenshot(path=str(OUT / "5-celular.png"))

    browser.close()

print()
# ignora: fonte do Google (sem internet no teste) e 401/404 que a API devolve de propósito
real = [e for e in console_errors if "ERR_TUNNEL_CONNECTION_FAILED" not in e and "status of 401" not in e and "status of 404" not in e]
print("erros no console (sem fonte/401/404 esperados):", real or "nenhum")
console_errors = real
if console_errors:
    problems.append("erros no console")
print("RESULTADO:", "tudo certo" if not problems else f"{len(problems)} problema(s): {problems}")
sys.exit(1 if problems else 0)
