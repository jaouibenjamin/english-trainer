/* The opening flow and the welcome film (36 s), behind the design flag (?ds=1). docs/INTRO.md "Opening flow".
   js/dsflag.js loads this file only when the flag is on and this device has not seen the film yet (localStorage
   wi_intro); with the flag off nothing of it is fetched or stored, and a device that has seen it gets no splash.
   - From the first paint the page is navy (dsflag's cover, html.wi-intro-pending); the game is laid out behind it.
   - "ניצני אופק" pops in, then "▶ צפייה בסרטון" with "עם קול": the one tap a browser needs before sound. The button and
     the logo both start the film; nothing plays by itself. "דלגו" is there from the first second; Escape = skip.
   - The film cross-fades in over the logo on its first frame. At the end "מתחילים" pops up.
   - Closing ("מתחילים", "דלגו", Escape) stores wi_intro=1 and fades the overlay out (0.45 s) onto the first screen,
     already laid out behind; focus goes to its first control. If the film never starts (10 s after the tap) or fails,
     "מתחילים" shows at once with a line, and wi_intro is not stored: it is offered again next time.
   - While the overlay is open (html.wi-intro-open, set by dsflag before any module runs) the game's own music, sound
     effects and voice stay silent and do not start (js/audio.js, js/state.js); they start only on 'wi-intro-closed'.
   - Captions of the narration are live text; a hidden tab pauses the film, and only a tap goes on.
   - Calm mode or prefers-reduced-motion: fades only (css/ds-intro.css).
   DOM is built with createElement and textContent only. The narration text is flagged for the teacher (docs/INTRO.md). */
const FILM='assets/al/intro/intro.hf_20261125_164702_e78eef89-88e1-4b0e-ab69-1469ee330bf6.mp4';   // 540 x 982, about 8.4 MB
const FILM_LIGHT='assets/al/intro/intro-light.hf_20261125_164702_e78eef89-88e1-4b0e-ab69-1469ee330bf6.mp4';   // 390 x 710, about 2.6 MB
/* The film tiers, best first: [the screen's pixels across the film at least, file]. The designer fixes the list
   (docs/INTRO.md); adding or removing a tier is one line here, no change to the choice below. An empty file is skipped,
   so a tier can be wired before its file lands. */
const TIERS=[
 [900,''],   // 1080 x 1920, about 11.6 MB (3x phones, the 2.625x Android): 'assets/al/intro/intro-fhd.hf_20261125_164702_e78eef89-88e1-4b0e-ab69-1469ee330bf6.mp4' once the art PR lands it
 [600,''],   // 720 x 1280, about 10.6 MB (2x phones): 'assets/al/intro/intro-hd.hf_20261125_164702_e78eef89-88e1-4b0e-ab69-1469ee330bf6.mp4' once the art PR lands it
 [0,FILM]];  // 540 x 982, about 8.4 MB
/* Which film, best first (review of the owner's iPhone test: Safari reports no connection, and the light film looked
   blurred on a 3x screen). The film fills the screen with object-fit: contain, so it needs (its drawn width) x (device
   pixel ratio) pixels across: the first tier whose minimum that reaches, then every smaller tier, then the light film.
   The connection only lowers that when the browser actually says it is slow (2g, 3g) or data saving is on: then the
   light film only. A browser that says nothing gets what its screen wants, never the light film by default.
   The rest of the list is the way down if a file fails before it plays (same tap). */
export function films(o){
 const env=o||{};const c=env.conn,tiers=env.tiers||TIERS;
 if(c&&(c.saveData===true||['slow-2g','2g','3g'].includes(c.effectiveType)))return[FILM_LIGHT];
 const w=+env.w||390,h=+env.h||844,dpr=+env.dpr||1,need=Math.min(w,h*540/982)*dpr;
 const i=tiers.findIndex(t=>need>=t[0]);
 return tiers.slice(i<0?tiers.length-1:i).map(t=>t[1]).filter(Boolean).concat(FILM_LIGHT);
}
const pick=()=>{try{return films({conn:navigator.connection,w:innerWidth,h:innerHeight,dpr:devicePixelRatio})}catch(e){return[FILM,FILM_LIGHT]}};
const LOGO='assets/al/intro/logo.webp';
const SOUND='assets/al/ui/sound-on.hf_20261124_204752_b82c7717-fa0a-4eef-b50e-de204f3e78e6.webp';
const START_MS=10000;   // the film has not started this long after the tap: say so and let the child in
/* [from, to, text] in seconds of the film, from the pauses in the narration */
const CUES=[
 [0.3,4.9,'הצלצול האחרון. נפרדים מהחברים, ויוצאים לדרך.'],
 [5.9,9.2,'הולכים יחד לאורך הים, כמו בכל יום.'],
 [11.2,14.6,'יושבים על הדשא, מדברים, צוחקים...'],
 [16.2,17.6,'ופתאום...'],
 [17.8,21.1,'מתוך הים עולה אי ענק!'],
 [23.0,26.6,'Hey kids! Are you ready for an adventure?\nהיי ילדים! מוכנים להרפתקה?'],
 [27.0,29.0,'Yeah, let\'s go!\nכן, יאללה!']];
/* the closing title, "ברוכים הבאים לניצני אופק!", is in the film itself from 32 s, so there is no caption for it */
const el=(t,c,txt)=>{const e=document.createElement(t);if(c)e.className=c;if(txt!=null)e.textContent=txt;return e};
const H=document.documentElement;

export function showIntro(){
 if(document.getElementById('wi-intro'))return;
 const box=el('div','wi-intro');box.id='wi-intro';box.dataset.s='splash';box.setAttribute('role','dialog');box.setAttribute('aria-modal','true');box.setAttribute('aria-label','ניצני אופק, סרטון פתיחה');
 const v=el('video','wi-intro__film');v.setAttribute('playsinline','');v.preload='none';v.muted=false;v.setAttribute('aria-hidden','true');
 const splash=el('div','wi-intro__splash');
 const logo=el('img','wi-intro__logo');logo.src=LOGO;logo.alt='ניצני אופק';logo.width=640;logo.height=201;
 const play=el('button','wi-intro__play');play.type='button';
 play.append(el('span','wi-intro__tri','▶'),el('span','','צפייה בסרטון'));play.firstChild.setAttribute('aria-hidden','true');
 const snd=el('p','wi-intro__snd');const si=el('img');si.src=SOUND;si.alt='';si.width=22;si.height=22;snd.append(si,el('span','','עם קול'));
 const dots=el('div','wi-intro__dots');dots.setAttribute('aria-hidden','true');dots.append(el('b'),el('b'),el('b'));
 splash.append(logo,play,snd,dots);
 const cap=el('p','wi-intro__cap');cap.hidden=true;
 const skip=el('button','wi-intro__skip','דלגו');skip.type='button';
 // shown only when the film cannot play; wi_intro is then not stored, so it is offered again on the next open (the
 // spec's "in the settings" waits for a settings row: docs/INTRO.md)
 const fail=el('p','wi-intro__fail','הסרטון לא נטען. ננסה שוב בפעם הבאה.');
 fail.hidden=true;
 const done=el('button','wi-intro__done','מתחילים');done.type='button';done.hidden=true;
 box.append(v,splash,cap,fail,done,skip);
 /* the rest of the page is inert while the film is open; it is laid out behind the overlay the whole time. The overlay
    can come before the page is fully read (a slow line): what is added to <body> afterwards is made inert too */
 const others=[];const hold=n=>{if(n.nodeType===1&&n!==box&&!n.inert){n.inert=true;others.push(n)}};
 [...document.body.children].forEach(hold);document.body.appendChild(box);
 const late=new MutationObserver(ms=>{for(const m of ms)m.addedNodes.forEach(hold)});late.observe(document.body,{childList:true});
 H.classList.add('wi-intro-open');H.classList.remove('wi-intro-pending');   // the overlay is the cover from now on
 let closed=false,failed=false,timer=0,played=false,list=[];
 const state=s=>{box.dataset.s=s};
 function close(){
  if(closed)return;closed=true;clearTimeout(timer);
  if(!failed)try{localStorage.setItem('wi_intro','1')}catch(e){}
  try{v.pause();v.removeAttribute('src');v.load()}catch(e){}
  document.removeEventListener('keydown',key);document.removeEventListener('visibilitychange',hide);
  late.disconnect();others.forEach(n=>{n.inert=false});
  /* the overlay fades out onto the first screen, whose panel rises into place; the game's sound may start now */
  state('out');H.classList.add('wi-intro-rise');H.classList.remove('wi-intro-open');
  try{dispatchEvent(new Event('wi-intro-closed'))}catch(e){}
  const first=document.querySelector('#view button:not([disabled]),#view input,#view a[href],#view [tabindex="0"]');
  try{if(first)first.focus({preventScroll:true})}catch(e){}
  setTimeout(()=>{box.remove();H.classList.remove('wi-intro-rise')},500);
 }
 function key(e){if(e.key==='Escape')close()}
 function start(){
  if(closed||box.dataset.s==='load'||box.dataset.s==='film')return;
  state('load');if(!v.getAttribute('src')){list=pick();v.src=list.shift()}
  clearTimeout(timer);timer=setTimeout(broken,START_MS);
  const p=v.play();if(p&&p.catch)p.catch(()=>{if(!closed&&box.dataset.s==='load'&&v.paused)state(v.currentTime>0?'pause':'splash')});
 }
 function broken(){if(closed)return;failed=true;clearTimeout(timer);try{v.pause()}catch(e){}cap.hidden=true;fail.hidden=false;done.hidden=false;state('end');done.focus()}
 /* a hidden tab pauses the film (and its sound); it goes on only when the child taps "watch" again */
 function hide(){if(document.hidden&&!v.paused){v.pause();state('pause')}}
 document.addEventListener('keydown',key);document.addEventListener('visibilitychange',hide);
 skip.addEventListener('click',close);done.addEventListener('click',close);
 play.addEventListener('click',start);logo.addEventListener('click',start);
 v.addEventListener('playing',()=>{played=true;clearTimeout(timer);if(!closed)state('film')});
 /* a file that fails before the film plays: the next one down the list (720, 540, light), the same tap; only when none
    is left does the line show */
 v.addEventListener('error',()=>{if(!v.getAttribute('src'))return;
  if(!played&&!closed&&list.length){v.src=list.shift();clearTimeout(timer);timer=setTimeout(broken,START_MS);const p=v.play();if(p&&p.catch)p.catch(()=>{});return}
  broken()});
 v.addEventListener('timeupdate',()=>{
  const t=v.currentTime,c=CUES.find(q=>t>=q[0]&&t<q[1]);
  /* one element per line, each with its own direction: an English first line must not turn the Hebrew line around */
  const k=c?c[2]:'';if(cap.dataset.k!==k){cap.dataset.k=k;cap.replaceChildren(...k.split('\n').filter(Boolean).map(t=>{const l=el('span','wi-intro__line',t);l.dir=/[֐-׿]/.test(t)?'rtl':'ltr';l.lang=l.dir==='rtl'?'he':'en';return l}))}
  cap.hidden=!c;
 });
 v.addEventListener('ended',()=>{cap.hidden=true;done.hidden=false;state('end');done.focus()});
 play.focus();
 return box;
}
/* as soon as <body> exists: not at DOMContentLoaded, which waits for the game's own scripts (seconds on a slow line,
   with only the navy cover to look at) */
window.__wiIntro=1;   // js/dsflag.js: this file arrived, the overlay is on its way
if(document.body)showIntro();
else{const mo=new MutationObserver(()=>{if(document.body){mo.disconnect();showIntro()}});mo.observe(document.documentElement,{childList:true})}
