// Covation Labs CMS: counts visits without cookies or stored identifiers (README "Analytics"). Published as /_cms/s.js.
// Its script tag: data-e (where to send, default /_cms/e), data-env, data-gpc (honour GPC/DNT), data-nf (the "not found" page).
// Draws nothing, so it never moves the page; listeners do almost nothing. The query string goes to the server, which keeps
// only utm_source, utm_medium, utm_campaign and ref from it. Written short on purpose
// (kit.min_js only drops these comment lines and indentation): keep it under 2 KB.
// Sends {t:'p'} a page view, {t:'l'} when the page is hidden or left (pagehide too, for browsers that skip visibilitychange on leaving) (ms visible, scroll %, LCP, FCP, TTFB, INP, CLS),
// {t:'e', k:'c'|'o'|'d'|'f'} a data-cms-event click, an outbound link, a download, a form sent.
// The server cleans the address (/about.html is /about). Short names: i page view id (random, this page only), u path, v ms visible, t visible since, c scroll %, l LCP, f FCP,
// b TTFB, x CLS (paint: the last entry is First Contentful Paint), y INP (slowest interaction), p/m/z the current layout shift window (value, first, last), q a frame waiting.
(()=>{
let w=window,d=document,n=navigator,L=location,s=d.currentScript,A=(o,e,h,x)=>o.addEventListener(e,h,x),g=a=>s.getAttribute('data-'+a),M=Math.round,T=()=>Date.now();
if(!s||w._cS||n.webdriver||g('gpc')!=null&&(n.globalPrivacyControl||n.doNotTrack==1))return;
w._cS=1;
let E=g('e')||'/_cms/e',R=d.referrer,i,u,v,t,c,l,f,b,x,y,p,m,z,q,
S=o=>{o.v=g('env');o=JSON.stringify(o);n.sendBeacon(E,o)||fetch(E,{method:'POST',body:o,keepalive:!0})},
D=()=>M((scrollY+innerHeight)*100/d.documentElement.scrollHeight),
V=()=>{i=(Math.random()+'').slice(2,12);u=L.pathname;v=0;c=D();p=m=z=x=y=0;t=!d.hidden&&T();
S({t:'p',i,u,r:R,q:L.search,w:screen.width,l:n.language,z:Intl.DateTimeFormat().resolvedOptions().timeZone,n:g('nf')!=null})},
H=()=>{t&&(v+=T()-t,t=0);S({t:'l',i,u,d:v,s:c,lcp:l,fcp:f,ttfb:b,inp:y,cls:x})},
Z=(k,a)=>S({t:'e',k,u,x:a}),
O=(e,h)=>{try{new PerformanceObserver(a=>a.getEntries().forEach(h)).observe({type:e,buffered:!0,durationThreshold:40})}catch(e){}},
F=()=>{L.pathname!=u&&(H(),R='',l=f=b=0,V())};
O('largest-contentful-paint',e=>l=e.startTime);
O('paint',e=>f=e.startTime);
O('layout-shift',e=>{if(!e.hadRecentInput){let a=e.startTime;a-z<1e3&&a-m<5e3?p+=e.value:(p=e.value,m=a);z=a;p>x&&(x=p)}});
O('event',e=>e.interactionId&&e.duration>y&&(y=e.duration));
O('navigation',e=>b=e.responseStart-(e.activationStart||0));
A(d,'visibilitychange',()=>d.hidden?H():t=T());
A(w,'pagehide',()=>t&&H());
A(w,'scroll',()=>q||(q=requestAnimationFrame(()=>{q=0;c=Math.max(c,D())})));
A(d,'click',e=>{let a=e.target,h=a.closest('[data-cms-event]');h&&Z('c',h.dataset.cmsEvent);a=a.closest('a[href]');
a&&a.host&&(a.hasAttribute('download')||/\.(pdf|zip|docx?|xlsx?|pptx?|csv|epub|mp[34]|dmg|exe|apk|7z)$/i.test(a.pathname)?Z('d',a.href):a.host!=L.host&&Z('o',a.href))},!0);
A(d,'submit',e=>{let o=e.target;Z('f',o.dataset.cmsEvent||(o._form||0).value||o.id||'form')},!0);
let Y=history.pushState;history.pushState=function(){Y.apply(this,arguments);F()};A(w,'popstate',F);
V()
})();
