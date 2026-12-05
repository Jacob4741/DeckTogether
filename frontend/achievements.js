/* Add after app.js. Uses the original reportPanel and deckSession. */
(() => {
  const panel = document.getElementById('reportPanel');
  if (!panel) return;
  const box = document.createElement('section'); box.className = 'jack-achievements';
  const title = document.createElement('h3'); title.textContent = '♛ Your achievements';
  const badges = document.createElement('p');
  const button = document.createElement('button'); button.type = 'button'; button.textContent = 'Claim Devnet certificate';
  const status = document.createElement('p'); status.setAttribute('role','status');
  const link = document.createElement('a'); link.target='_blank'; link.rel='noopener noreferrer'; link.hidden=true;
  const note = document.createElement('small'); note.textContent = 'Optional public Solana Devnet record. No name, room code, or chat is published. Test network only.';
  box.append(title,badges,button,status,link,note); panel.append(box);
  let generation=0;
  const receiptKey=()=>{const id=sessionStorage.getItem('jackAccountId');return id?'jackReceipts:'+id:'jackReceipts'};
  const session = () => JSON.parse(sessionStorage.getItem('deckSession') || 'null');
  const base = () => (window.DECK_API || '').replace(/\/$/,'');
  async function call(path, auth) {
    const res=await fetch(base()+'/api/achievements/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code:auth.code,token:auth.token})});
    if(!res.ok) {let message='Achievement request failed ('+res.status+')';try{const x=await res.json();if(typeof x.detail==='string')message=x.detail;}catch{}throw Error(message);}
    return res.json();
  }
  function display(r) {
    if(!r) return;
    const verified=['confirmed','finalized'].includes(r.status);
    status.textContent=verified?'✓ Verified on Solana Devnet':r.status==='pending'?'Submitted or awaiting confirmation. Check status again.':'Not verified: '+r.status;
    link.href='https://explorer.solana.com/tx/'+encodeURIComponent(r.signature)+'?cluster=devnet';
    link.textContent='View transaction on Solana Explorer ↗';link.hidden=false;
    button.disabled=r.status!=='pending';button.textContent=r.status==='pending'?'Check transaction status':'Certificate requested';
    if(verified) {
      try {const saved=JSON.parse(localStorage.getItem(receiptKey())||'[]');if(!saved.some(x=>x.signature===r.signature))localStorage.setItem(receiptKey(),JSON.stringify([r,...saved].slice(0,100)));} catch{}
    }
  }
  async function preview() {
    const id=++generation; const auth=session(); button.disabled=true; link.hidden=true; badges.textContent='';status.textContent='Checking achievements…';button.textContent='Claim Devnet certificate';
    if(!auth)return;
    try {const data=await call('preview',auth);if(id!==generation)return;badges.textContent=data.badges.join(' • ');status.textContent=data.enabled?'':'Blockchain certificate unavailable on this server.';button.disabled=!data.enabled;if(data.receipt)display(data.receipt);}catch(e){if(id===generation)status.textContent=e.message;}
  }
  button.onclick=async()=>{const id=generation;const auth=session();if(!auth)return;button.disabled=true;status.textContent='Contacting Solana Devnet…';try{const r=await call('claim',auth);if(id===generation)display(r);}catch(e){if(id===generation){status.textContent=e.message;button.disabled=false;}}};
  new MutationObserver(()=>{if(!panel.hidden)preview();else generation++;}).observe(panel,{attributes:true,attributeFilter:['hidden']});
  if(!panel.hidden)preview();
  const dashboard=document.getElementById('dashboard');
  if(dashboard){const history=document.createElement('section');history.className='jack-achievements';dashboard.append(history);const render=()=>{history.replaceChildren();const h=document.createElement('h3');h.textContent='Verified achievements';history.append(h);try{for(const r of JSON.parse(localStorage.getItem(receiptKey())||'[]')){const p=document.createElement('p');p.textContent=r.badges.join(' • ')+' — ';const a=document.createElement('a');a.href='https://explorer.solana.com/tx/'+encodeURIComponent(r.signature)+'?cluster=devnet';a.textContent='Verify receipt ↗';a.target='_blank';a.rel='noopener noreferrer';p.append(a);history.append(p);}}catch{}};new MutationObserver(()=>{if(!dashboard.hidden)render();}).observe(dashboard,{attributes:true,attributeFilter:['hidden']});}
})();
