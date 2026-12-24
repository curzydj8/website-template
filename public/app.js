async function j(u,o){const r=await fetch(u,o);return r.json()}
function apply(s){const r=document.documentElement.style;r.setProperty('--primary',s.theme.primary);r.setProperty('--bg',s.theme.bg);r.setProperty('--text',s.theme.text);r.setProperty('--font',s.font.family);r.setProperty('--fs',s.font.size+'px');r.setProperty('--lh',s.font.lineHeight);r.setProperty('--mw',s.layout.maxWidth+'px');r.setProperty('--sp',s.layout.spacing+'px');r.setProperty('--radius',s.layout.radius+'px');
document.querySelector('.logo').innerHTML=(s.logoImage?`<img src="${s.logoImage}" style="height:32px;vertical-align:middle"> `:'')+s.logoText;
document.querySelector('nav').innerHTML=s.nav.map(n=>`<a href="${n.href}">${n.label}</a>`).join('');
document.querySelector('footer').textContent=s.footer;}
async function render(){const s=await j('/api/settings');apply(s);const m=document.querySelector('main');
 if(location.pathname=='/list'){const ps=await j('/api/posts');m.innerHTML='<h1>文章列表</h1>'+ps.map(p=>`<div class="block"><a href="/post/${p.id}">${p.title}</a><p>${p.body}</p></div>`).join('');return}
 if(location.pathname.startsWith('/post/')){const p=await j('/api/posts/'+location.pathname.split('/').pop());m.innerHTML=`<h1>${p.title}</h1><p>${p.body}</p>`;return}
 const pg=await j('/api/pages/home');let html='';
 for(const b of pg.blocks){if(b.type=='hero')html+=`<section class="block" style="text-align:${b.props.align}"><h1 style="color:${b.props.color}">${b.props.title}</h1><p>${b.props.subtitle}</p>${(b.children||[]).map(c=>`<a class="btn" href="${c.props.href}">${c.props.text}</a>`).join('')}</section>`;
 else if(b.type=='text')html+=`<section class="block"><h2>${b.props.title}</h2><p>${b.props.body}</p></section>`;
 else if(b.type=='posts'){const ps=await j('/api/posts');html+=`<section class="block"><h2>${b.props.title}</h2>`+ps.slice(0,b.props.limit).map(p=>`<p><a href="/post/${p.id}">${p.title}</a></p>`).join('')+'</section>'}}
 m.innerHTML=html;}
render();
