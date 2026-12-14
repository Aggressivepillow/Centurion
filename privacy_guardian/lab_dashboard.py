"""Static same-origin dashboard. Synthetic records only; never stores a token."""
HTML="""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Privacy Guardian | Synthetic laboratory</title><link rel="stylesheet" href="/dashboard.css"><script src="/dashboard.js" defer></script></head>
<body><main><header><p class="eyebrow">PRIVACY GUARDIAN / LABORATORY</p><h1>Subject records</h1><p>Local synthetic fixtures only. No real personal information or external removal requests.</p></header>
<section><h2>Session</h2><form id="login"><label for="bootstrap">Local bootstrap token</label><input id="bootstrap" type="password" autocomplete="off" required maxlength="43"><!-- MFA --><button>Sign in</button></form>
<button id="logout" disabled>Revoke session</button><p id="status" role="status" aria-live="polite">Locked</p></section>
<section><h2>Encrypted fixtures</h2><div class="actions"><button id="refresh" disabled>Refresh</button></div>
<form id="new-record"><label for="label">Synthetic label</label><input id="label" required maxlength="110" pattern="synthetic-[a-z0-9_\\-]{1,100}" placeholder="synthetic-example" disabled><button id="create" disabled>Create fixture</button></form>
<div class="table"><table><thead><tr><th>Label</th><th>State</th><th>Revision</th><th>Action</th></tr></thead><tbody id="records"></tbody></table></div></section>
<footer>PostgreSQL subject isolation • No live broker actions • Session token held in memory</footer></main></body></html>"""
CSS="""*{box-sizing:border-box}body{margin:0;background:#f4f6f8;color:#182631;font:16px system-ui,sans-serif}main{max-width:900px;margin:auto;padding:28px}header{padding:8px 0 18px;border-bottom:2px solid #16736a}h1{font-size:2rem;margin:5px 0}h2{font-size:1.2rem;margin-top:0}.eyebrow{font-size:.8rem;letter-spacing:.09em;color:#11675e;font-weight:700}section{background:white;border:1px solid #d6dfe5;padding:22px;margin:18px 0;border-radius:10px}form{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:14px}input,button,select{font:inherit;padding:9px 12px;border-radius:6px;border:1px solid #adbcc7}button{background:#11675e;color:white;border:0;cursor:pointer}button:disabled{background:#9ca8af;cursor:not-allowed}input{max-width:100%}button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #3777b3;outline-offset:2px}.table{overflow:auto}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:12px;border-bottom:1px solid #dfe5ea}th{font-size:.85rem;color:#53636e}footer{font-size:.85rem;color:#53636e}.actions{margin-bottom:12px}"""
JS="""'use strict';
(() => {
  let token = null, epoch = 0, busy = false, expiryTimer = null, expiresAt = 0;
  const $ = id => document.getElementById(id);
  const status = text => { $('status').textContent = text; };
  function lock(text) {
    token = null; epoch++; clearTimeout(expiryTimer); expiryTimer = null; expiresAt = 0;
    $('records').replaceChildren(); $('bootstrap').value = ''; if($('otp')) $('otp').value='';
    $('label').value = ''; controls(); status(text);
  }
  function expired() {
    if(token && Date.now()>=expiresAt) {lock('Session expired. Sign in again.');return true;}
    return false;
  }
  function controls() {
    for (const id of ['logout','refresh','create','label']) $(id).disabled = !token || busy;
    $('bootstrap').disabled = !!token || busy;
    if($('otp')) $('otp').disabled=!!token||busy;
    $('login').querySelector('button').disabled = !!token || busy;
    for (const control of $('records').querySelectorAll('button,select')) control.disabled = busy || !token;
  }
  async function request(path, method='GET', body, secret=token, otp=null) {
    const headers = {Authorization: 'Bearer ' + secret};
    if (otp!==null) headers['X-PG-OTP']=otp;
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    const response = await fetch(path,{method,headers,body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',credentials:'omit',redirect:'error'});
    if (response.status===401) { lock('Session invalid or expired. Sign in again.'); throw new Error('unauthorized'); }
    if (!response.ok) throw new Error('Request rejected or unavailable');
    return response.json();
  }
  async function perform(fn) {
    if (busy || expired()) return;
    busy = true; controls();
    try { await fn(); }
    catch (_) { if(token) status('Operation unavailable or changed. Refresh before another attempt.'); }
    finally { busy = false; controls(); }
  }
  async function refresh() {
    const generation=epoch;
    const data=await request('/records');
    if (!token || generation!==epoch) return;
    $('records').replaceChildren();
    for (const row of data.records) {
      const tr=document.createElement('tr');
      for (const value of [row.value.label,row.value.state,String(row.revision)]) {
        const cell=document.createElement('td');cell.textContent=value;tr.append(cell);
      }
      const cell=document.createElement('td'), select=document.createElement('select');
      for (const state of ['planned','reviewed','closed']) {
        const opt=document.createElement('option');opt.value=state;opt.textContent=state;select.append(opt);
      }
      select.value=row.value.state;select.setAttribute('aria-label','New fixture state');
      const btn=document.createElement('button');btn.type='button';btn.textContent='Update';
      btn.addEventListener('click',()=>perform(async()=>{
        if(!token || generation!==epoch)return;
        await request('/records/'+encodeURIComponent(row.id),'PUT',{label:row.value.label,state:select.value,revision:row.revision});
        await refresh();
      }));
      cell.append(select,btn);tr.append(cell);$('records').append(tr);
    }
    status('Authenticated • '+data.records.length+' synthetic records shown');
  }
  $('login').addEventListener('submit',e=>{
    e.preventDefault();if(busy||token)return;
    const secret=$('bootstrap').value;$('bootstrap').value='';
    const otp=$('otp')?$('otp').value:null;if($('otp'))$('otp').value='';
    perform(async()=>{try{
      const started=Date.now(), generation=epoch;
      const r=await request('/session','POST',undefined,secret,otp);
      if(generation!==epoch)return;
      token=r.access_token;epoch++;expiresAt=started+Math.min(900,r.expires_in)*1000;
      if(expired())return;
      expiryTimer=setTimeout(()=>lock('Session expired. Sign in again.'),Math.max(0,expiresAt-Date.now()));
      await refresh();
    }catch(_){lock('Sign-in rejected or unavailable.');}});
  });
  $('logout').addEventListener('click',()=>perform(async()=>{
    try {await request('/session','DELETE');lock('Session revoked.');}
    catch(_){lock('Local token discarded; server revocation not confirmed.');}
  }));
  $('refresh').addEventListener('click',()=>perform(refresh));
  $('new-record').addEventListener('submit',e=>{
    e.preventDefault();if(!token||busy)return;
    perform(async()=>{await request('/records','POST',{label:$('label').value,state:'planned'});$('label').value='';await refresh();});
  });
  document.addEventListener('visibilitychange',()=>expired());
  window.addEventListener('focus',()=>expired());
  window.addEventListener('pagehide',()=>lock('Locked'));
  controls();
})();"""
