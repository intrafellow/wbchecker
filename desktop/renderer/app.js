import { initNeon3D } from './neon3d.js';
import { initLottie } from './lottie.js';

const $ = (sel) => document.querySelector(sel);

let running = false;
let unsubscribe = null;

const el = {
  log: () => $('#log'),
  anim: () => $('#anim'),
  vpn: () => $('#vpnStatus'),
  progressOrb: () => $('#progressOrb'),
  logsPanel: () => $('#logsPanel'),
  toggleLogs: () => $('#toggleLogs'),
  geminiModal: () => $('#geminiModal'),
  geminiInput: () => $('#geminiKey'),
  geminiSave: () => $('#geminiSave'),
  geminiCancel: () => $('#geminiCancel'),
  alerts: () => $('#alerts'),
};

function showAlert(message, { variant = 'error', timeout = 5200 } = {}) {
  const stack = el.alerts();
  if (!stack) return;
  const node = document.createElement('div');
  node.className = `alert ${variant}`;
  node.innerHTML = `
    <div class="alert-content">
      <span class="alert-text">${escapeHtml(message)}</span>
      <button class="alert-close" title="Закрыть" aria-label="Закрыть">×</button>
    </div>`;
  stack.appendChild(node);
  requestAnimationFrame(() => node.classList.add('in'));

  const close = () => {
    node.classList.remove('in');
    node.classList.add('out');
    setTimeout(() => node.remove(), 220);
  };
  node.querySelector('.alert-close')?.addEventListener('click', close);
  if (timeout > 0) setTimeout(close, timeout);
}
function escapeHtml(s) {
  return String(s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;')
    .replace(/>/g, '&gt;').replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

function setRunning(v) {
  running = v;
  el.anim()?.classList.toggle('hidden', !v);
  document.body.classList.toggle('busy', v);
  el.progressOrb()?.classList.toggle('hidden', !v);
}

function appendLog(kind, text) {
  const pre = el.log(); if (!pre) return;
  const prefix = kind === 'stderr' ? '⚠ ' : '';
  pre.textContent += prefix + (text ?? '');
  pre.scrollTop = pre.scrollHeight;
}

async function fetchJsonSafe(url, timeoutMs=4000){
  const ctrl=new AbortController(); const t=setTimeout(()=>ctrl.abort(),timeoutMs);
  try{ const res=await fetch(url,{signal:ctrl.signal}); const txt=await res.text(); try{ return {ok:true,json:JSON.parse(txt)} }catch{ return {ok:false} } }
  catch{ return {ok:false} } finally{ clearTimeout(t) }
}
function normCountryFields(o){ if(!o||typeof o!=='object') return {}; return { ip:o.ip||o.query||null, code:(o.country_code||o.countryCode||o.country_iso||o.country||'').toString().slice(0,2).toUpperCase(), name:o.country_name||o.country||o.country_name_en||null }; }
async function provider_ipapi(){ const r=await fetchJsonSafe('https://ipapi.co/json/'); if(!r.ok||!r.json)return null; const {ip,code,name}=normCountryFields(r.json); if(!code)return null; return {ip,code,name,confident:true}; }
async function provider_ipwho(){ const r=await fetchJsonSafe('https://ipwho.is/'); if(!r.ok||!r.json||r.json.success===false)return null; const {ip,code,name}=normCountryFields(r.json); if(!code)return null; return {ip,code,name,confident:true}; }
async function provider_ifconfig(){ const r=await fetchJsonSafe('https://ifconfig.co/json'); if(!r.ok||!r.json)return null; const {ip}=r.json; const code=(r.json.country_iso||'').toUpperCase(); const name=r.json.country||null; if(!code)return null; return {ip,code,name,confident:true}; }
async function provider_ipify_then_ipapi(){ const r1=await fetchJsonSafe('https://api.ipify.org?format=json'); if(!r1.ok||!r1.json||!r1.json.ip)return null; const ip=r1.json.ip; const r2=await fetchJsonSafe(`https://ipapi.co/${encodeURIComponent(ip)}/json/`); if(!r2.ok||!r2.json)return {ip,code:null,name:null,confident:false}; const {code,name}=normCountryFields(r2.json); if(!code)return {ip,code:null,name:null,confident:false}; return {ip,code,name,confident:true}; }
async function robustIpCheck(){ const ps=[provider_ipapi,provider_ipwho,provider_ifconfig,provider_ipify_then_ipapi]; for(const p of ps){ try{const r=await p(); if(r&&(r.code||!r.confident)) return r;}catch{} } return {ip:null,code:null,name:null,confident:false}; }
async function checkVpn(){
  const pill=el.vpn(); pill.textContent='VPN: проверка...'; pill.className='vpn-pill';
  const r=await robustIpCheck();
  if(r.code==='RU'){ pill.textContent=`IP: ${r.ip||'—'} · Russia`; pill.className='vpn-pill bad'; return {isRU:true,data:r}; }
  if(r.code&&r.code!=='RU'){ pill.textContent=`IP: ${r.ip||'—'} · ${r.name||r.code}`; pill.className='vpn-pill ok'; return {isRU:false,data:r}; }
  pill.textContent='VPN: не удалось определить'; pill.className='vpn-pill warn';
  showAlert('Не удалось определить VPN. Продолжаем без проверки.', { variant:'warn', timeout:4200 });
  return {isRU:null,data:r};
}

async function getGeminiKey() {
  try { return await window.wb?.getEnv('GEMINI_API_KEY') || await window.wb?.getEnv('GOOGLE_API_KEY'); }
  catch { return null; }
}
async function setGeminiKey(value) { await window.wb?.setEnv({ GOOGLE_API_KEY: value, GEMINI_API_KEY: value }); }

function openGeminiModal(prefill='') {
  el.geminiInput().value = prefill || '';
  el.geminiModal().classList.remove('hidden');
  el.geminiInput().focus();
  return new Promise((resolve) => {
    const onSave = async () => {
      const val = el.geminiInput().value.trim();
      el.geminiModal().classList.add('hidden');
      cleanup();
      resolve(val || null);
    };
    const onCancel = () => { el.geminiModal().classList.add('hidden'); cleanup(); resolve(null); };
    const onEnter = (e) => { if (e.key === 'Enter') onSave(); };
    const cleanup = () => {
      el.geminiSave().removeEventListener('click', onSave);
      el.geminiCancel().removeEventListener('click', onCancel);
      el.geminiInput().removeEventListener('keydown', onEnter);
    };
    el.geminiSave().addEventListener('click', onSave);
    el.geminiCancel().addEventListener('click', onCancel);
    el.geminiInput().addEventListener('keydown', onEnter);
  });
}
async function ensureGeminiKey() {
  const existing = (await getGeminiKey()) || '';
  if (existing) return existing;
  const entered = await openGeminiModal('');
  if (!entered) {
    showAlert('Gemini API Key не указан', { variant:'error' });
    throw new Error('Gemini API Key не указан');
  }
  await setGeminiKey(entered);
  showAlert('Gemini ключ сохранён', { variant:'ok', timeout:2600 });
  return entered;
}

function payloadCommon(){
  return {
    excel:$('#excel').value,
    sheet:$('#sheet')?.value||'Лист1',
    column:$('#column')?.value||'brand',
    samples:Number($('#samples')?.value)||5,
    headless:$('#headless')?.checked||false,
    artifactsDir:'debug'
  };
}

async function runWithStream(invoker, payload){
  if(!invoker){
    showAlert('Системная ошибка: мост IPC не готов', { variant:'error' });
    return;
  }
  if(running) return;
  setRunning(true);
  const pre = el.log(); if (pre) pre.textContent='';
  unsubscribe = window.wb.onProcData((msg)=>{
    if(msg.type==='stdout'||msg.type==='stderr') appendLog(msg.type,msg.chunk);
    if(msg.type==='exit'){ setRunning(false); if(unsubscribe) unsubscribe(); }
  });
  try{ await invoker(payload); } catch(e){
    showAlert(`Ошибка запуска: ${String(e)}`, { variant:'error' });
    setRunning(false);
  }
}

function bindUI(){
  $('#btnRun')?.addEventListener('click', async ()=>{
    const p=payloadCommon();
    if(!p.excel) return showAlert('Укажите Excel для Batch', { variant:'warn' });
    await runWithStream(window.wb?.runBatch,{
      ...p,
      sheet:p.sheet||'Лист1',
      xlsxOut:'wb_summary_wb_agent_1_fix.xlsx',
      outFile:'wb_batch_1_fix.json',
      logFile:'wb_batch_1_fix.log',
      dump:'unknown'
    });
  });

  $('#btnRunCountry')?.addEventListener('click', async ()=>{
    const p=payloadCommon();
    if(!p.excel) return showAlert('Укажите Excel для Country', { variant:'warn' });
    await runWithStream(window.wb?.runBatchCountry,{
      excel:p.excel, sheet:p.sheet||'Лист1', samples:p.samples, headless:p.headless,
      xlsxOut:'wb_summary_country.xlsx', artifactsDir:p.artifactsDir,
      outFile:'wb_batch_country_logs.json', logFile:'wb_batch_country_logs.log', dump:'unknown'
    });
  });
  $('#btnGeminiKey')?.addEventListener('click', async ()=>{
    const cur = (await getGeminiKey()) || '';
    const entered = await openGeminiModal(cur);
    if (entered) { await setGeminiKey(entered); showAlert('Gemini ключ сохранён', { variant:'ok', timeout:2600 }); }
  });
  $('#btnRunReports')?.addEventListener('click', async ()=>{
    try { await ensureGeminiKey(); }
    catch { return; }

    if($('#blockReports').checked){
      const vpn=await checkVpn();
      if(vpn.isRU===true) return showAlert('Блок: IP=RU. Включите VPN/Proxy.', { variant:'error' });
    }
    const a=$('#xlsxSeller').value, b=$('#xlsxCountry').value;
    if(!a||!b) return showAlert('Укажите оба файла для отчётов', { variant:'warn' });

    await runWithStream(window.wb?.runReports,{
      xlsxSeller:a, xlsxCountry:b, outDir:'out', xlsxMode:'multi_sheet', opinionMode:true, logFile:'out/reports_cli.log'
    });
  });

  $('#btnKill')?.addEventListener('click', ()=>window.wb?.kill());
  $('#btnCheckVpn')?.addEventListener('click', ()=>checkVpn());

  $('#pickExcel')?.addEventListener('click', async ()=>{
    const f=await window.wb?.chooseFile({multi:false}); if(f) $('#excel').value=f;
  });
  $('#pickSeller')?.addEventListener('click', async ()=>{
    const f=await window.wb?.chooseFile({multi:false}); if(f) $('#xlsxSeller').value=f;
  });
  $('#pickCountry')?.addEventListener('click', async ()=>{
    const f=await window.wb?.chooseFile({multi:false}); if(f) $('#xlsxCountry').value=f;
  });

  el.toggleLogs()?.addEventListener('click', ()=>{
    el.logsPanel().classList.toggle('hidden');
    el.toggleLogs().textContent = el.logsPanel().classList.contains('hidden') ? 'Показать логи' : 'Скрыть логи';
  });
}

window.onerror = (m,src,l,c,e)=>{ appendLog('stderr', `\n[JS] ${m} @ ${src}:${l}:${c}\n`); if(e?.stack) appendLog('stderr', String(e.stack)+'\n'); };
window.onunhandledrejection = (ev)=> appendLog('stderr', `\n[Promise] ${String(ev.reason)}\n`);

window.addEventListener('DOMContentLoaded', ()=>{
  try{ initLottie(el.anim()); }catch{}
  try{ initNeon3D(document.getElementById('logoCanvas')); }catch{}
  bindUI();
});
