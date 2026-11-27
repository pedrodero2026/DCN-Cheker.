/* Verificador de DCNs — front-end ligado ao back-end (API em /api). */
const $ = (selector, root = document) => root.querySelector(selector);
const escapeHTML = (value) => String(value ?? '').replace(/[&<>"']/g, character => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[character]));
const icons = {
  document:'<rect x="4" y="3" width="16" height="18" rx="2"/><path d="m9 12 2 2 4-4"/>',
  check:'<circle cx="12" cy="12" r="9"/><path d="m8 12 2.5 2.5L16 9"/>',
  minus:'<circle cx="12" cy="12" r="9"/><path d="M8 12h8"/>',
  cross:'<circle cx="12" cy="12" r="9"/><path d="m9 9 6 6m0-6-6 6"/>',
  upload:'<path d="M12 16V4m-4 4 4-4 4 4"/><path d="M4 16v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"/>',
  plus:'<path d="M12 5v14M5 12h14"/>',
  arrowLeft:'<path d="m14 18-6-6 6-6"/>',
  close:'<path d="M18 6 6 18M6 6l12 12"/>',
  info:'<circle cx="12" cy="12" r="10"/><path d="M12 11v5m0-8h.01"/>',
  file:'<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h6"/>',
  menu:'<path d="M4 6h16M4 12h16M4 18h16"/>',
  lock:'<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>'
};
function icon(name, className = '') { return `<svg class="${className}" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${icons[name] || icons.info}</svg>`; }

const PASSWORD_MIN = 8;
const state = {
  session:null, booting:true,
  history:null,            // null = ainda não carregado
  report:null, pageError:null,
  selectedFile:null, filter:'all', authTab:'login',
  menuOpen:false, modal:null, deleteTarget:null, loading:false, busy:false
};

/* ---------- API ---------- */
class ApiError extends Error { constructor(message, status) { super(message); this.status = status; } }
async function api(path, { method = 'GET', body, form } = {}) {
  const options = { method, credentials: 'same-origin', headers: {} };
  if (body !== undefined) { options.headers['Content-Type'] = 'application/json'; options.body = JSON.stringify(body); }
  else if (form) options.body = form;
  let response;
  try { response = await fetch('/api' + path, options); }
  catch { throw new ApiError('Não foi possível falar com o servidor. Verifique sua conexão e tente de novo.', 0); }
  let data = null;
  if (response.status !== 204) { try { data = await response.json(); } catch { /* resposta sem JSON */ } }
  if (!response.ok) throw new ApiError(typeof data?.detail === 'string' ? data.detail : 'Algo deu errado. Tente novamente.', response.status);
  return data;
}
function resetSession() { state.session = null; state.history = null; state.report = null; state.selectedFile = null; state.loading = false; state.modal = null; state.deleteTarget = null; state.pageError = null; }
function sessionExpired() {
  resetSession(); toast('Sua sessão expirou. Entre novamente.');
  if (location.hash === '#entrar') render(); else location.hash = '#entrar';
}

/* ---------- helpers de apresentação ---------- */
const dateFormat = new Intl.DateTimeFormat('pt-BR', { timeZone: 'America/Sao_Paulo', day: '2-digit', month: '2-digit', year: 'numeric' });
function fmtDate(iso) { const d = new Date(iso); return isNaN(d) ? '' : dateFormat.format(d); }
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
function grade(score){return score>=70?'good':score>=45?'partial':'low'}
function gradeText(score){return score>=70?'Alinhado':score>=45?'Parcial':'Baixo'}
function statusText(status,full=false){return ({good:'Alinhada',partial:full?'Parcialmente alinhada':'Parcial',low:'Não alinhada'})[status]}
function statusBadge(text,status){return `<span class="status-badge ${status}">${escapeHTML(text)}</span>`}
function disclaimer(extra=''){return `<p class="disclaimer ${extra}">A análise é gerada por IA e serve de apoio. A decisão final cabe ao professor ou ao colegiado do curso.</p>`}
function infoBanner(text){return `<div class="demo-banner">${icon('info')}<span>${escapeHTML(text)}</span></div>`}
function brand(){return `<a class="brand" href="${state.session?'#enviar':'#entrar'}" aria-label="Verificador de DCNs, página inicial"><span class="brand-icon">${icon('document')}</span><span>Verificador de DCNs</span></a>`}
function header(active){const name=state.session?.name || '';const initial=name.trim().charAt(0).toUpperCase();return `<header class="topbar">${brand()}<button class="mobile-menu" data-action="menu" aria-label="Abrir menu" aria-expanded="${state.menuOpen}">${icon('menu')}</button><nav class="topnav ${state.menuOpen?'open':''}" aria-label="Navegação principal"><a class="nav-link ${active==='upload'?'active':''}" href="#enviar">Enviar documento</a><a class="nav-link ${active==='history'||active==='report'?'active':''}" href="#historico">Meu histórico</a><div class="profile"><span class="avatar">${escapeHTML(initial)}</span><span>${escapeHTML(name)}</span></div><button class="nav-link" data-action="logout">Sair</button></nav></header>`}

/* ---------- telas ---------- */
function renderAuth(){
  const register=state.authTab==='register';
  return `<main class="auth-page screen"><section class="auth-side">${brand()}<div class="auth-story"><h1>Confira se suas questões conversam com a DCN de Medicina.</h1><ul class="auth-points"><li>${icon('check')}<span>Envie provas e exercícios em PDF ou DOCX</span></li><li>${icon('check')}<span>Receba um parecer por questão, com sugestões de ajuste</span></li><li>${icon('check')}<span>Guarde o histórico de todos os documentos analisados</span></li></ul></div><footer>Projeto acadêmico integrado · PUC Minas</footer></section><section class="auth-main"><div class="auth-card"><div class="tabs" role="tablist" aria-label="Acesso"><button data-action="tab-login" role="tab" aria-selected="${!register}" class="${!register?'active':''}">Entrar</button><button data-action="tab-register" role="tab" aria-selected="${register}" class="${register?'active':''}">Criar conta</button></div>${register?`<h2>Crie sua conta</h2><p class="intro">Comece a organizar seus documentos e relatórios.</p><form id="register-form"><div class="field"><label for="register-name">Nome completo</label><input id="register-name" name="name" autocomplete="name" placeholder="Seu nome" required minlength="2" maxlength="70" /></div><div class="field"><label for="register-email">E-mail</label><input id="register-email" type="email" name="email" autocomplete="email" placeholder="voce@exemplo.com" required maxlength="254" /></div><div class="field"><label for="register-password">Senha</label><input id="register-password" type="password" name="password" autocomplete="new-password" placeholder="Mínimo de ${PASSWORD_MIN} caracteres" required minlength="${PASSWORD_MIN}" maxlength="128" /></div><div class="field"><label for="register-confirm">Confirme a senha</label><input id="register-confirm" type="password" name="confirm" autocomplete="new-password" placeholder="Repita sua senha" required minlength="${PASSWORD_MIN}" maxlength="128" /></div><button class="button primary full" type="submit">Criar conta</button></form><p class="auth-bottom">Já tem uma conta? <button data-action="tab-login">Entrar.</button></p>`:`<h2>Bem-vindo de volta</h2><p class="intro">Entre para enviar documentos e ver seu histórico.</p><form id="login-form"><div class="field"><label for="login-email">E-mail</label><input id="login-email" type="email" name="email" autocomplete="email" placeholder="voce@exemplo.com" required maxlength="254" /></div><div class="field"><label for="login-password"><span>Senha</span><button class="text-button" type="button" data-action="forgot">Esqueci a senha</button></label><input id="login-password" type="password" name="password" autocomplete="current-password" placeholder="Sua senha" required maxlength="128" /></div><button class="button primary full" type="submit">Entrar</button></form><p class="auth-bottom">Ainda não tem conta? Use a aba <button data-action="tab-register">Criar conta.</button></p>`}</div></section></main>`;
}

function renderUpload(){
  const f=state.selectedFile;
  return `<div class="screen">${header('upload')}<main class="content upload-content"><h1>Verifique um exercício ou prova</h1><p class="lead">Envie o arquivo e a IA confere, questão por questão, se ele corresponde às Diretrizes Curriculares Nacionais do curso de Medicina.</p><div id="upload-zone" class="upload-zone" aria-label="Área de envio de documentos"><span class="upload-icon">${icon('upload')}</span>${f?`<h3>Documento selecionado</h3><div class="selected-file"><span class="file-type">${escapeHTML(f.name.split('.').pop().toUpperCase())}</span><div class="file-info"><strong title="${escapeHTML(f.name)}">${escapeHTML(f.name)}</strong><small>${(f.size/1024/1024).toFixed(2)} MB · pronto para análise</small></div><button data-action="clear-file" aria-label="Remover arquivo">${icon('close')}</button></div>`:`<h3>Arraste o arquivo aqui</h3><p>ou escolha um arquivo do seu computador</p>`}<label class="button outline" for="document-file">${f?'Trocar arquivo':'Escolher arquivo'}</label><input id="document-file" type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" aria-label="Selecionar arquivo PDF ou DOCX"/><span class="small">PDF ou DOCX · até 10 MB</span></div><div class="normative-panel"><div class="field"><label for="normative">Referência normativa</label><select id="normative"><option value="medicina">Medicina · DCN 2025 (Resolução CNE/CES nº 3/2025)</option><option disabled>Outros cursos · referências a configurar</option></select></div><button class="button primary" data-action="analyze" ${!f?'disabled':''}>${icon('check')} Analisar alinhamento</button></div><p class="upload-note">O texto do documento é enviado à IA (Google Gemini) para análise. Guardamos apenas o resultado, não o arquivo enviado.</p><div class="steps"><div class="step"><span class="step-number">1</span><div><h3>Envie o documento</h3><p>Prova, lista de exercícios ou simulado em PDF ou DOCX.</p></div></div><div class="step"><span class="step-number">2</span><div><h3>A IA compara com a DCN</h3><p>Cada questão é avaliada quanto a eixo, competências e nível cognitivo.</p></div></div><div class="step"><span class="step-number">3</span><div><h3>Receba o relatório</h3><p>Nota geral, lacunas e sugestões de ajuste para cada questão.</p></div></div></div>${disclaimer()}</main></div>`;
}

function renderHistory(){
  const rows=state.history;
  let body;
  if(state.pageError)body=`<div class="empty-state">${icon('info')}<h3>Não foi possível carregar o histórico</h3><p>${escapeHTML(state.pageError.message)}</p><button class="button outline" data-action="reload">Tentar de novo</button></div>`;
  else if(rows===null)body=`<div class="empty-state" role="status"><span class="spinner"></span><h3>Carregando seu histórico…</h3></div>`;
  else if(!rows.length)body=`<div class="empty-state">${icon('file')}<h3>Nenhum documento analisado</h3><p>Comece enviando sua primeira prova ou exercício.</p><a href="#enviar" class="button primary">Enviar documento</a></div>`;
  else body=`<div class="history-table-wrap"><table class="history-table"><thead><tr><th>Documento</th><th>Enviado em</th><th>Questões</th><th>Alinhamento</th><th>Ações</th></tr></thead><tbody>${rows.map(item=>`<tr><td><div class="doc-cell"><span class="file-type">${escapeHTML(item.ext)}</span><span>${escapeHTML(item.name)}</span></div></td><td>${escapeHTML(fmtDate(item.created_at))}</td><td>${item.count}</td><td>${statusBadge(`${item.score} · ${gradeText(item.score)}`,grade(item.score))}</td><td class="actions"><div class="row-actions"><a class="text-button" href="#relatorio/${encodeURIComponent(item.id)}">Ver relatório</a><button class="text-button danger" data-action="ask-delete" data-id="${escapeHTML(item.id)}" aria-label="Excluir ${escapeHTML(item.name)}">Excluir</button></div></td></tr>`).join('')}</tbody></table><div class="history-total">${plural(rows.length,'análise','análises')} no total</div></div>`;
  const first=(state.session?.name||'').split(' ')[0];
  return `<div class="screen">${header('history')}<main class="content history-content"><div class="page-heading"><div><h1>Olá, ${escapeHTML(first)}</h1><p>Estes são os documentos que você enviou para análise.</p></div><a class="button primary" href="#enviar">${icon('plus')} Nova análise</a></div>${body}<p class="history-footnote">Os relatórios ficam disponíveis apenas na sua conta. Guardamos apenas o resultado da análise, não o arquivo enviado.</p></main></div>`;
}

function renderQuestion(q){return `<article class="card question-card"><div class="question-top"><h3>Questão ${escapeHTML(q.number)}</h3>${statusBadge(statusText(q.status,true),q.status)}</div><p class="question-prompt">${escapeHTML(q.prompt)}</p><div class="question-meta"><div><span>Eixo da DCN</span><p>${escapeHTML(q.axis)}</p></div><div><span>Nível cognitivo</span><p>${escapeHTML(q.level)}</p></div><div><span>Competências</span><p>${escapeHTML(q.competences)}</p></div></div><div class="reason"><label>Justificativa</label><p>${escapeHTML(q.reason)}</p></div>${q.suggestion?`<div class="reason suggestion"><label>Sugestão de ajuste</label><p>${escapeHTML(q.suggestion)}</p></div>`:''}</article>`}

function renderReportPage(){
  const err=state.pageError, item=state.report;
  if(err)return `<div class="screen">${header('report')}<main class="content report-content"><a class="back-link" href="#historico">${icon('arrowLeft')} Voltar ao histórico</a><h1>${err.status===404?'Relatório não encontrado':'Não foi possível abrir o relatório'}</h1><p class="muted">${err.status===404?'Este relatório não existe ou foi excluído.':escapeHTML(err.message)}</p><a href="#historico" class="button outline">Voltar ao histórico</a></main></div>`;
  if(!item)return `<div class="screen">${header('report')}<main class="content report-content"><div class="empty-state" role="status"><span class="spinner"></span><h3>Carregando relatório…</h3></div></main></div>`;
  return renderReport(item);
}
function renderReport(item){
  const status=grade(item.score);const color=status==='good'?'#16845b':status==='partial'?'#b57b00':'#c73d38';
  const q=item.questions;const shown=state.filter==='all'?q:q.filter(x=>x.status===state.filter);
  const groups=[{key:'all',label:'Todas'},{key:'good',label:'Alinhada'},{key:'partial',label:'Parcialmente alinhada'},{key:'low',label:'Não alinhada'}];
  const levelText={good:'Contemplado',partial:'Pouco contemplado',low:'Não contemplado'};
  const levelIcon={good:['check','#14805a'],partial:['minus','#b67b09'],low:['cross','#bd3933']};
  const coverage=item.coverage.map(c=>`<div class="coverage-row"><span class="indicator" style="color:${levelIcon[c.level][1]}">${icon(levelIcon[c.level][0])}</span><div><strong>${escapeHTML(c.axis)}</strong><small>${plural(c.count,'questão','questões')}</small></div>${statusBadge(levelText[c.level],c.level)}</div>`).join('');
  const n=item.unassigned;
  const foot=n===0?'Todas as questões foram associadas a um eixo da DCN.':n===1?'1 questão não pôde ser associada a nenhum eixo da DCN.':`${n} questões não puderam ser associadas a nenhum eixo da DCN.`;
  const recs=item.recommendations.length?item.recommendations.map(x=>`<li>${escapeHTML(x)}</li>`).join(''):'<li>Nenhuma recomendação adicional.</li>';
  return `<div class="screen">${header('report')}<main class="content report-content"><a class="back-link" href="#historico">${icon('arrowLeft')} Voltar ao histórico</a><div class="report-head"><div><h1>${escapeHTML(item.name)}</h1><p>Analisado em ${escapeHTML(fmtDate(item.created_at))} · ${plural(item.count,'questão','questões')} · Referência: Medicina, DCN 2025</p></div><a href="#enviar" class="button outline">Analisar outro documento</a></div>${item.truncated?infoBanner('O documento era muito longo e só o início dele foi analisado. Divida a prova em partes para uma análise completa.'):''}<div class="report-top"><section class="card score-card" aria-label="Nota ${item.score} de 100"><div class="score-ring" style="--score:${item.score};--ring-color:${color}"><div class="score-inner"><b>${item.score}</b><span>de 100</span></div></div>${statusBadge(`Alinhamento ${status==='good'?'alinhado':status==='partial'?'parcial':'baixo'}`,status)}</section><section class="card opinion-card"><h3>Parecer geral</h3><p>${escapeHTML(item.summary)}</p></section></div><section class="card coverage-card"><h3>Cobertura da DCN</h3>${coverage}<div class="coverage-foot">${foot}</div></section><section class="card recommendations-card"><h3>Recomendações gerais</h3><ol>${recs}</ol></section><div class="questions-heading"><h2>Parecer por questão</h2><div class="filters" role="group" aria-label="Filtrar questões">${groups.map(g=>`<button class="filter ${state.filter===g.key?'active':''}" data-filter="${g.key}" aria-pressed="${state.filter===g.key}">${g.label} (${g.key==='all'?q.length:q.filter(x=>x.status===g.key).length})</button>`).join('')}</div></div><div class="questions-list">${shown.length?shown.map(renderQuestion).join(''):'<div class="report-empty">Não há questões nesta categoria.</div>'}</div>${disclaimer('report-disclaimer')}</main></div>`;
}

function renderModal(){
  if(state.modal==='forgot')return `<div class="modal-backdrop" data-action="close-modal-backdrop"><div class="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title"><div class="modal-head"><h2 id="modal-title">Recuperar senha</h2><button class="icon-button" data-action="close-modal" aria-label="Fechar">${icon('close')}</button></div><p>A recuperação de senha por e-mail ainda não está disponível nesta versão. Se você esqueceu a senha, peça ajuda ao administrador do sistema.</p><div class="modal-actions"><button class="button outline" data-action="close-modal">Entendi</button></div></div></div>`;
  if(state.modal==='delete'&&state.deleteTarget)return `<div class="modal-backdrop" data-action="close-modal-backdrop"><div class="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title"><div class="modal-head"><h2 id="modal-title">Excluir análise</h2><button class="icon-button" data-action="close-modal" aria-label="Fechar">${icon('close')}</button></div><p>Excluir o relatório de <strong>${escapeHTML(state.deleteTarget.name)}</strong>? Esta ação não pode ser desfeita.</p><div class="modal-actions"><button class="button outline" data-action="close-modal">Cancelar</button><button class="button danger" data-action="confirm-delete" ${state.busy?'disabled':''}>Excluir</button></div></div></div>`;
  return '';
}
function renderLoading(){return `<div class="loading-overlay" role="status" aria-live="polite"><div class="loading-card"><span class="spinner"></span><h2>Analisando o documento</h2><p>A IA está comparando cada questão com a DCN de Medicina. Isso pode levar até um minuto. Não feche esta página.</p><div class="loading-steps"><span class="active"></span><span class="active"></span><span></span></div></div></div>`}

/* ---------- navegação ---------- */
function route(){return location.hash.replace(/^#/,'')|| (state.session?'enviar':'entrar')}
function render(){
  if(state.booting)return;
  const r=route();
  let html='';
  if(!state.session || r==='entrar')html=renderAuth();
  else if(r==='historico')html=renderHistory();
  else if(r.startsWith('relatorio/'))html=renderReportPage();
  else html=renderUpload();
  $('#app').innerHTML=html+renderModal()+(state.loading?renderLoading():'');
  if(r==='enviar'&&state.session)bindUpload();
}
let navToken=0;
async function onRoute(){
  const token=++navToken;
  const r=route();
  state.menuOpen=false;state.filter='all';state.pageError=null;
  if(state.booting)return;
  if(!state.session){ if(r!=='entrar'){location.hash='#entrar';return} render();return }
  if(r==='entrar'){go('enviar');return}
  if(r==='historico'){
    render(); // mostra o que já está em memória enquanto atualiza
    try{const rows=await api('/analyses');if(token!==navToken)return;state.history=rows;render()}
    catch(err){if(token!==navToken)return;if(err.status===401)return sessionExpired();if(state.history===null)state.pageError={status:err.status,message:err.message};else toast(err.message);render()}
    return;
  }
  if(r.startsWith('relatorio/')){
    const id=decodeURIComponent(r.slice('relatorio/'.length));
    if(state.report?.id===id){render();return}
    state.report=null;render();
    try{const rep=await api('/analyses/'+encodeURIComponent(id));if(token!==navToken)return;state.report=rep;render()}
    catch(err){if(token!==navToken)return;if(err.status===401)return sessionExpired();state.pageError={status:err.status,message:err.message};render()}
    return;
  }
  render();
}
function go(path){state.modal=null;if(location.hash==='#'+path){onRoute();window.scrollTo(0,0)}else location.hash='#'+path}
let toastTimer;
function toast(message){const el=$('#toast');el.textContent=message;el.classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.classList.remove('show'),4200)}

/* ---------- envio de arquivo ---------- */
function fileChosen(file){
  if(!file)return;
  const ext=file.name.split('.').pop().toLowerCase();
  if(!['pdf','docx'].includes(ext)){toast('Formato inválido. Escolha um documento PDF ou DOCX.');return}
  if(file.size>10*1024*1024){toast('O documento ultrapassa o limite de 10 MB.');return}
  if(file.size===0){toast('Este arquivo está vazio. Selecione outro documento.');return}
  state.selectedFile=file;render();toast('Documento selecionado. Clique em "Analisar alinhamento".');
}
function bindUpload(){const input=$('#document-file');if(!input)return;input.addEventListener('change',e=>fileChosen(e.target.files?.[0]));const zone=$('#upload-zone');zone.addEventListener('dragover',e=>{e.preventDefault();zone.classList.add('dragover')});zone.addEventListener('dragleave',e=>{if(!zone.contains(e.relatedTarget))zone.classList.remove('dragover')});zone.addEventListener('drop',e=>{e.preventDefault();zone.classList.remove('dragover');fileChosen(e.dataTransfer?.files?.[0])})}

/* ---------- eventos ---------- */
document.addEventListener('submit',async event=>{
  const form=event.target;
  if(!['login-form','register-form'].includes(form.id))return;
  event.preventDefault();
  const data=new FormData(form);const button=event.submitter;
  const email=String(data.get('email')).trim();const password=String(data.get('password'));
  try{
    if(form.id==='register-form'){
      if(password!==String(data.get('confirm'))){toast('As senhas digitadas não coincidem.');return}
      if(password.length<PASSWORD_MIN){toast(`Use uma senha com pelo menos ${PASSWORD_MIN} caracteres.`);return}
      if(button)button.disabled=true;
      state.session=await api('/auth/register',{method:'POST',body:{name:String(data.get('name')).trim(),email,password}});
      toast('Conta criada. Bem-vindo(a)!');
    }else{
      if(button)button.disabled=true;
      state.session=await api('/auth/login',{method:'POST',body:{email,password}});
      toast('Você entrou na sua conta.');
    }
    state.history=null;state.report=null;
    go('enviar');
  }catch(err){toast(err.message)}
  finally{if(button&&button.isConnected)button.disabled=false}
});
document.addEventListener('click',async event=>{
  const control=event.target.closest('[data-action]');if(!control)return;
  const action=control.dataset.action;
  if(action==='tab-login'||action==='tab-register'){state.authTab=action==='tab-login'?'login':'register';render()}
  else if(action==='logout'){try{await api('/auth/logout',{method:'POST'})}catch{/* sai mesmo assim */}resetSession();go('entrar');toast('Você saiu da sua conta.')}
  else if(action==='menu'){$('.topnav')?.classList.toggle('open');control.setAttribute('aria-expanded',String($('.topnav')?.classList.contains('open')))}
  else if(action==='clear-file'){state.selectedFile=null;render()}
  else if(action==='forgot'){state.modal='forgot';render()}
  else if(action==='close-modal'){state.modal=null;state.deleteTarget=null;render()}
  else if(action==='close-modal-backdrop'&&event.target===control){state.modal=null;state.deleteTarget=null;render()}
  else if(action==='reload')onRoute();
  else if(action==='ask-delete'){const item=state.history?.find(x=>x.id===control.dataset.id);if(item){state.deleteTarget=item;state.modal='delete';render()}}
  else if(action==='confirm-delete'&&state.deleteTarget&&!state.busy){
    const target=state.deleteTarget;state.busy=true;render();
    try{
      await api('/analyses/'+encodeURIComponent(target.id),{method:'DELETE'});
      toast('Análise excluída.');
    }catch(err){
      if(err.status===401){state.busy=false;return sessionExpired()}
      if(err.status===404)toast('Esta análise já tinha sido excluída.');else{toast(err.message);state.busy=false;render();return}
    }
    state.history=(state.history||[]).filter(x=>x.id!==target.id);
    if(state.report?.id===target.id)state.report=null;
    state.modal=null;state.deleteTarget=null;state.busy=false;render();
  }
  else if(action==='analyze'&&state.selectedFile&&!state.loading){
    state.loading=true;render();
    const form=new FormData();form.append('file',state.selectedFile);
    try{
      const report=await api('/analyses',{method:'POST',form});
      state.report=report;state.history=null;state.selectedFile=null;state.loading=false;
      go('relatorio/'+report.id);toast('Análise concluída.');
    }catch(err){
      state.loading=false;
      if(err.status===401){sessionExpired();return}
      render();toast(err.message);
    }
  }
});
document.addEventListener('click',event=>{
  const button=event.target.closest('[data-filter]');if(!button)return;
  state.filter=button.dataset.filter;render();
});
document.addEventListener('keydown',event=>{if(event.key==='Escape'&&state.modal&&!state.busy){state.modal=null;state.deleteTarget=null;render()}});
window.addEventListener('hashchange',()=>{onRoute();window.scrollTo(0,0)});

/* ---------- início: descobre se já existe uma sessão ---------- */
(async function boot(){
  try{state.session=await api('/auth/me')}
  catch(err){state.session=null;if(err.status!==401)toast(err.message)}
  state.booting=false;
  onRoute();
})();
