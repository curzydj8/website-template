// CSRF double-submit: fetch token once, attach header to all writes
window._csrfReady=(async()=>{try{const r=await fetch('/api/csrf');if(r.ok)window._csrf=(await r.json()).csrf}catch(e){}})();
const _fetch=window.fetch;
window.fetch=async(u,o={})=>{await window._csrfReady;
 if(o.method&&o.method!=='GET'){o.headers={...(o.headers||{}),'X-CSRF-Token':window._csrf||''}}
 return _fetch(u,o)};
