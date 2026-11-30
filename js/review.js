/* The daily review, "החזרה של היום" (docs/features/review.md; the designer's mock docs/mock/review.html).
   Only on a device given ?learn=1 (which also switches the history on). Loaded with import() from the hub's card and the
   #review address only, so it adds nothing to any first load. Built on the learning history (js/hist.js): what is due,
   then weak, then one new item; at most 10; mixed. Points through the levels' own award path (10 right the first time,
   4 right on its return). Once a day: after it, the hub's card says there is nothing today.
   PR-D: a word already at box 2 is asked as recall (letter tiles, mode 'r'); only recall climbs past box 2 (js/hist.js). */
import {S,save,saveLocal,award,mark,say,hush,esc,shuffle,isOpen,reduced} from './state.js';
import * as ST from './state.js';
import * as HI from './hist.js';   // pickReview is newer than the last ship: read guarded (tests/cache_mix.py)
import {WORDS,ISLANDS,T} from './data.js';
import {POOL,XSKILL,PIC} from './xdata.js';
import {m2i,i2m,add,sub,M_ISLANDS} from './mdata.js';

/* the defaults the owner can change (docs/features/review.md, "Defaults") */
export const RV={max:10,fresh:1,back:3,bothWays:true,glow:2,showMe:3,spell:[3,9]};   // recall: the right tile glows after `glow` wrong letters in a row, "תראו לי" after `showMe`; words of spell[0] to spell[1] letters
const learnOn=()=>{try{return localStorage.getItem('wi_learn')==='1'}catch(e){return false}};
const today=()=>typeof HI.dayNo==='function'?HI.dayNo():0;

/* ---------- what can be asked ---------- */
const islOf=w=>ISLANDS.find(i=>i.levels.some(l=>l[1]===w.p));
const WMAP=new Map(WORDS.map(w=>[w.en,w]));
const XMAP=new Map();(function walk(o){if(Array.isArray(o))o.forEach(walk);else if(o&&typeof o==='object'){if(typeof o.k==='string'){if(o.type==='choice'&&typeof o.opts==='function')XMAP.set(o.k,o)}else Object.values(o).forEach(walk)}})(POOL);
const SKILLS={conv:['m2i','i2m'],add:['add-ff','add-ff-c','add-mf','add-mf-c','add-mm','add-mm-c'],sub:['sub-ff','sub-mf','sub-mf-b','sub-mm','sub-mm-b','sub-wm']};
const mOpen=()=>{const t=Object.values(S.m&&S.m.st||{}).reduce((a,v)=>a+(+v||0),0);return M_ISLANDS.filter(i=>t>=i.need)};
/* a new exercise of one skill (the generators make the skill from the numbers, so ask until it is that one) */
function exercise(skill){const[k,c]=skill.split('-').slice(1),f=skill==='m2i'?()=>m2i():skill==='i2m'?()=>i2m():skill.startsWith('add')?()=>add(k,c==='c'):()=>sub(k,c==='b');
 let p=f();for(let j=0;j<20&&p.skill!==skill;j++)p=f();return p}
function pool(){
 const open=ISLANDS.filter(isOpen),words=WORDS.filter(w=>{const i=islOf(w);return i&&open.includes(i)}).map(w=>'w:'+w.en);
 const skills=[...new Set(mOpen().flatMap(i=>SKILLS[i.mode]||[]))].map(s=>'m:'+s);
 const allow=new Set([...words,...skills,...[...XMAP.keys()].map(k=>'x:'+k)]);
 return{allow,fresh:shuffle([...words,...skills])}}
function plan(day=today()){
 if(!learnOn())return[];
 if(!S.h&&typeof HI.migrateHist==='function')try{HI.migrateHist(S)}catch(e){}
 try{const{allow,fresh}=pool();return typeof HI.pickReview==='function'?HI.pickReview(S.h,allow,fresh,day,RV.max,RV.fresh):[]}catch(e){return[]}}
/* for the hub's card: how many questions today (0: none today, or already done today) */
/* done: today's review is over (the hub then says so); n 0 and not done: too little to review yet (the hub keeps its focus card) */
export function card(){if(!learnOn())return null;if(S.rv===today())return{n:0,done:true};return{n:plan().length}}

/* ---------- drawing ---------- */
const SEA='assets/al/bg/sea.hf_20261124_210013_f6e9010a-f742-47cc-a849-a034fbb86389.webp';
const STAR='assets/al/ui/star.hf_20261124_204752_16b19e69-f69a-402a-afa5-c5d057da9e7b.webp';
const SAY='<svg viewBox="0 0 24 24" width="28" height="28" aria-hidden="true"><path d="M4 9h4l5-4v14l-5-4H4z" fill="#0B1E3F"/><path d="M16 8.5a5 5 0 0 1 0 7M18.5 6a8.5 8.5 0 0 1 0 12" stroke="#0B1E3F" stroke-width="2.2" fill="none" stroke-linecap="round"/></svg>';
const bdi=t=>`<bdi dir="ltr">${esc(t)}</bdi>`;
const he=t=>/[֐-׿]/.test(t);
const fr=f=>{const w=f.w?`<span class="rv-w">${f.w}</span>`:'';return f.n?`<span class="rv-mx">${w}<span class="fr"><b>${f.n}</b><b>${f.d}</b></span></span>`:w||'0'};
/* recall: a single word of 3 to 9 letters (every tile a letter), mixed so the tiles never already spell it (as js/scramble.js) */
const SPELL=w=>/^[A-Za-z]+$/.test(w)&&w.length>=RV.spell[0]&&w.length<=RV.spell[1];
const mixOf=w=>{const a=[...w.toLowerCase()];if(new Set(a).size<2)return a;let m;do{m=shuffle(a)}while(m.join('')===a.join(''));return m};
const boxOf=k=>{try{const e=typeof HI.item==='function'&&S.h&&HI.item(S.h,k);return e?e[0]:0}catch(e){return 0}};
const pic=w=>{const i=PIC.indexOf(w);if(i<0)return'';return`<span class="xpic" role="img" aria-label="${esc(w)}" style="background-position:${i%6*20}% ${(Math.floor(i/6)*100/3).toFixed(3)}%"></span>`};

/* one question of a key: {key, kind, html (the card), opts [{t (html), v, ok, why, tag}], fix (the right answer, html)} */
function question(key,n){
 const kind=key.slice(0,2),id=key.slice(2);
 if(kind==='w:'){const w=WMAP.get(id);if(!w)return null;const i=islOf(w);
  if(SPELL(w.en)&&boxOf(key)>=2)return{key,w,recall:true,kindLine:`מילה · ${i?i.he:''}`,big:`<span class="word he">${esc(w.he)}</span>`,say:w.en,ask:'איך כותבים באנגלית?',opts:[],
   fix:`${bdi(w.en)} = ${esc(w.he)}`,again:'המילה תחזור בעוד 3 שאלות'};
  const same=WORDS.filter(x=>x!==w&&x.he!==w.he&&islOf(x)===i);
  const en=!RV.bothWays||n%2===0,others=shuffle(same.length>=3?same:WORDS.filter(x=>x!==w&&x.he!==w.he)).slice(0,3);
  const opts=shuffle([w,...others]).map(x=>({t:en?esc(x.he):bdi(x.en),v:x.en,ok:x===w}));
  return{key,w,kindLine:`מילה · ${i?i.he:''}`,big:en?`<span class="word">${esc(w.en)}</span>`:`<span class="word he">${esc(w.he)}</span>`,say:en?w.en:'',ask:en?'מה הפירוש?':'איך אומרים באנגלית?',opts,
   fix:`${bdi(w.en)} = ${esc(w.he)}`,again:'המילה תחזור בעוד 3 שאלות'}}
 if(kind==='x:'){const it=XMAP.get(id);if(!it)return null;const o=it.opts();const opts=(it.fixed?o:shuffle(o)).map(t=>({t:he(t)?esc(t):bdi(t),v:t,ok:t===it.a}));
  return{key,kindLine:`מבחן · ${XSKILL[it.skill]?XSKILL[it.skill].he:''}`,big:`${it.pic?pic(it.pic):''}${it.big?`<span class="word">${esc(it.big)}</span>`:''}${it.sent?`<span class="sent" dir="ltr">${esc(it.sent).replace('___','<i class="gap"></i>')}</span>`:''}`,
   ask:esc(it.q),opts,fix:`התשובה: ${he(it.a)?esc(it.a):bdi(it.a)}`,tip:it.tip||'',again:'השאלה תחזור בעוד 3 שאלות'}}
 if(kind==='m:'){const p=exercise(id),isl=M_ISLANDS.find(i=>(SKILLS[i.mode]||[]).includes(id));
  const alts=[...p.alts.filter(a=>a.tag),...p.alts.filter(a=>!a.tag)].slice(0,2);
  const opts=shuffle([{f:p.ans,ok:true},...alts]).map(a=>({t:fr(a.f),v:a.f.w+' '+a.f.n+'/'+a.f.d,ok:!!a.ok,why:a.why||'',tag:a.tag||''}));
  const ex=p.b?`${fr(p.a)}<span>${p.op}</span>${fr(p.b)}`:fr(p.a);
  return{key,kindLine:`שברים · ${isl?isl.he:''}`,big:`<span class="ex" dir="ltr">${ex}<span>=</span><span class="qm">?</span></span>`,ask:esc(p.ask||(p.op==='+'?'כמה זה יחד?':'כמה נשאר?')),opts,
   fix:`התשובה: <span class="ex sm" dir="ltr">${fr(p.ans)}</span>`,steps:p.steps||[],again:'השאלה תחזור בעוד 3 שאלות'}}
 return null}

/* ---------- a session ---------- */
async function css(){if(document.querySelector('link[data-rv]'))return;const l=document.createElement('link');l.rel='stylesheet';l.href='css/review.css';l.dataset.rv='1';
 await new Promise(r=>{l.onload=l.onerror=r;document.head.appendChild(l);setTimeout(r,2000)})}
export async function start(view,ctx){
 if(!learnOn()){ctx.go('');return null}
 const day=today(),keys=S.rv===day?[]:plan(day);
 if(!keys.length){ctx.go('');return null}
 await css();if(!ctx.live())return null;
 /* every question is made now; one that cannot be made (content gone since) is left out, not counted */
 const items=keys.map((k,j)=>({k,j,q:question(k,j),res:null,tag:''})).filter(i=>i.q),N=items.length;   // res: 'ok' right the first time, 'back' wrong first
 if(!N){ctx.go('');return null}
 let queue=[...items],cur=null,shown=0,alive=true,nextT=0,mastered='',answered=false;
 const root=document.createElement('section');root.className='rv';
 root.innerHTML=`<img class="sea" src="${SEA}" alt=""><div class="streak"></div><div class="shade"></div><div class="lay"><div class="wi-hd"><button class="wi-back" data-rv="back" aria-label="חזרה">→</button><span class="plate"><span class="ol">החזרה של היום</span></span><span class="chipx" id="rvn"></span></div><div class="dots" id="rvd"></div><div class="body" id="rvb"></div></div>`;
 view.replaceChildren(root);
 const $=s=>root.querySelector(s);
 const dots=()=>{$('#rvd').innerHTML=items.map(it=>`<i class="${it===cur?'now':it.res||''}"></i>`).join('');$('#rvn').innerHTML=bdi(`${Math.min(N,items.filter(i=>i.res).length+(cur&&!cur.res?1:0))} / ${N}`)};
 function show(){if(!alive)return;cur=queue.shift();if(!cur)return end();answered=false;
  const q=cur.q;dots();
  $('#rvb').innerHTML=`<div class="q"><span class="kind">${esc(q.kindLine)}</span>${q.big}${q.say?`<button class="say" data-rv="say" aria-label="להשמיע">${SAY}</button>`:''}<span class="ask">${q.ask}</span></div>
   ${q.recall?tilesHtml():`<div class="opts${q.opts.length===3?' three':''}">${q.opts.map((o,i)=>`<button class="opt" data-rv="pick" data-i="${i}"><span>${o.t}</span></button>`).join('')}</div>`}<div class="bot" id="rvf"></div>`}
 /* recall: the slots of the word and its mixed tiles; a wrong letter is not placed */
 function tilesHtml(){const w=cur.q.w.en;cur.t=mixOf(w).map(ch=>({ch,used:false}));cur.pos=0;cur.row=0;cur.miss=0;
  return`<div class="spell"><p class="rv-slots" dir="ltr" lang="en" aria-label="המילה עד עכשיו">${[...w].map(()=>'<i></i>').join('')}</p>
   <div class="rv-tiles" dir="ltr">${cur.t.map((t,i)=>`<button class="rv-tile" data-rv="tile" data-i="${i}" lang="en" aria-label="${esc(t.ch)}">${esc(t.ch)}</button>`).join('')}</div>
   <p class="rv-msg" id="rvm" role="status" aria-live="polite"></p></div>`}
 function tap(i){if(answered||!cur||!cur.q.recall)return;const t=cur.t[i];if(!t||t.used)return;
  const w=cur.q.w.en,want=w[cur.pos].toLowerCase(),b=root.querySelector(`[data-rv="tile"][data-i="${i}"]`);
  if(t.ch===want){t.used=true;b.disabled=true;b.classList.add('used');const sl=root.querySelectorAll('.rv-slots i')[cur.pos];sl.textContent=w[cur.pos];sl.classList.add('on');
   cur.pos++;cur.row=0;$('#rvm').textContent='';root.querySelectorAll('.rv-tile.glow').forEach(x=>x.classList.remove('glow'));
   if(cur.pos===w.length)spelled();return}
  cur.row++;cur.miss++;$('#rvm').innerHTML=`האות הבאה היא לא ${bdi(t.ch)}`;
  if(!reduced()){b.classList.remove('shake');void b.offsetWidth;b.classList.add('shake')}
  if(cur.row>=RV.glow){const j=cur.t.findIndex(x=>!x.used&&x.ch===want),g=root.querySelector(`[data-rv="tile"][data-i="${j}"]`);if(g)g.classList.add('glow')}   // two wrong in a row: the right tile glows
  if(cur.miss>=RV.showMe&&!$('#rvshow'))$('#rvf').innerHTML='<button class="rv-show" id="rvshow" data-rv="showme">תראו לי</button>'}
 function spelled(){answered=true;const first=!cur.back,clean=!cur.miss;root.querySelectorAll('.rv-tile').forEach(b=>b.disabled=true);
  if(first){if(clean){cur.res='ok';record(cur,true,'')}else{cur.res='back';record(cur,true,'','slip');again()}}else award(T.ptsLater);
  if(clean||!first){$('#rvf').innerHTML=`<span class="rv-ok">${first?'כתבתם בעצמכם! זה הכי חזק לזיכרון':'זוכרים!'}</span>`;dots();nextT=setTimeout(show,1400);return}
  $('#rvf').innerHTML=`<div class="fb soft"><span class="t"><i>✓</i>כתבתם! עם כמה אותיות לא נכונות בדרך</span><span class="back"><i>↻</i>${cur.q.again}</span></div><button class="gold" data-rv="next">הבא</button>`;dots()}
 function showMe(){if(answered||!cur||!cur.q.recall)return;answered=true;const first=!cur.back,w=cur.q.w.en;
  root.querySelectorAll('.rv-slots i').forEach((sl,j)=>{sl.textContent=w[j];sl.classList.add('on')});$('#rvm').textContent='';const tl=$('.rv-tiles');if(tl)tl.remove();   // the word is written: no old hint, no tile left glowing
  if(first){cur.res='back';record(cur,false,'');again()}
  $('#rvf').innerHTML=`<div class="fb soft"><span class="t"><i>✎</i>לא נורא, נחזור על זה עוד מעט</span><span class="pair">${cur.q.fix}</span>${first?`<span class="back"><i>↻</i>${cur.q.again}</span>`:''}</div><button class="gold" data-rv="next">הבא</button>`;dots()}
 const again=()=>{cur.back=true;queue.splice(Math.min(RV.back,queue.length),0,cur)};
 function record(it,ok,tag,how){const before=typeof HI.isMastered==='function'&&S.h&&HI.isMastered(S.h,it.k);
  const rc=!!it.q.recall,clean=ok&&how!=='slip';   // slip: spelled, with wrong letters on the way (right, not first: keeps the box)
  if(it.k.startsWith('w:')&&clean&&!rc)mark(it.q.w,true);   // the level's own path: knowledge, counts, history, 10 points
  else{if(it.k.startsWith('w:')&&how!=='slip'){const w=it.q.w,t=S.st[w.en]||[0,0];S.w[w.en]=clean?Math.min(3,(S.w[w.en]||0)+1):0;S.st[w.en]=[t[0]+1,t[1]+(clean?0:1)]}
   if(typeof ST.recordAnswer==='function')ST.recordAnswer(it.k,{ok:!!ok,first:clean,tag,mode:rc?'r':'c'});
   if(clean)award(T.ptsFirst);else save()}
  if(ok&&!before&&!mastered&&it.k.startsWith('w:')&&typeof HI.isMastered==='function'&&S.h&&HI.isMastered(S.h,it.k))mastered=it.q.w.en}
 function pick(i){if(answered||!cur)return;answered=true;const q=cur.q,o=q.opts[i],btns=[...root.querySelectorAll('.opt')];
  btns.forEach((b,j)=>b.classList.add(q.opts[j].ok?'right':j===i?'wrong':'dim'));btns.forEach(b=>b.disabled=true);
  const first=!cur.back;
  if(o.ok){if(first){cur.res='ok';record(cur,true,'')}else award(T.ptsLater);
   $('#rvf').innerHTML='<span class="rv-ok">זוכרים!</span>';dots();nextT=setTimeout(show,900);return}
  if(first){cur.res='back';cur.tag=o.tag||'';record(cur,false,cur.tag);again()}
  $('#rvf').innerHTML=`<div class="fb"><span class="t"><i>!</i>לא נורא, נחזור על זה עוד מעט</span><span class="pair">${q.fix}</span>${o.why?`<span class="tip">${esc(o.why)}</span>`:q.tip?`<span class="tip">${esc(q.tip)}</span>`:''}${!first&&q.steps&&q.steps.length?`<span class="steps"><b>כך פותרים:</b>${q.steps.map(s=>`<span class="tip">${esc(s)}</span>`).join('')}</span>`:''}${first?`<span class="back"><i>↻</i>${q.again}</span>`:''}</div><button class="gold" data-rv="next">הבא</button>`;
  dots()}
 function end(){cur=null;S.rv=day;saveLocal();const right=items.filter(i=>i.res==='ok').length;
  let tom=0;try{tom=typeof HI.pickReview==='function'?HI.pickReview(S.h,pool().allow,[],day+1,RV.max,0).length:0}catch(e){}   // what tomorrow's review would ask
  $('#rvd').innerHTML=items.map(it=>`<i class="${it.res==='ok'?'ok':'back'}"></i>`).join('');$('#rvn').innerHTML=bdi(`${N} / ${N}`);
  $('#rvb').innerHTML=`<div class="end"><img class="pic" src="${STAR}" alt=""><span class="ol t">סיימתם את החזרה של היום!</span><span class="big" dir="ltr">${right} / ${N}</span><span class="sub">זכרתם בפעם הראשונה</span>
   ${mastered?`<div class="mast"><img src="${STAR}" alt=""><span>המילה ${bdi(mastered)} כבר שלכם! זכרתם אותה גם אחרי כמה ימים</span></div>`:''}${tom?`<span class="tom">מחר מחכות לכם עוד ${bdi(tom)} שאלות</span>`:''}
   <button class="gold" data-rv="home">חזרה לבית</button></div>`}
 const onClick=e=>{const b=e.target.closest('[data-rv]');if(!b||!root.contains(b))return;const a=b.dataset.rv;
  if(a==='back'||a==='home')return ctx.go('');if(a==='say'&&cur&&cur.q.say)return say(cur.q.say);if(a==='pick')return pick(+b.dataset.i);if(a==='tile')return tap(+b.dataset.i);if(a==='showme')return showMe();if(a==='next'){clearTimeout(nextT);show()}};
 root.addEventListener('click',onClick);
 /* a keyboard on recall: a letter takes the first unused tile with that letter */
 const onKey=e=>{if(!alive||answered||!cur||!cur.q.recall||e.ctrlKey||e.metaKey||e.altKey||!/^[a-z]$/i.test(e.key))return;const i=cur.t.findIndex(x=>!x.used&&x.ch===e.key.toLowerCase());if(i<0)return;e.preventDefault();tap(i)};
 document.addEventListener('keydown',onKey);
 if(navigator.webdriver)window.__rv={items:()=>items.map(i=>({k:i.k,res:i.res})),cur:()=>cur&&{k:cur.k,back:!!cur.back,recall:!!cur.q.recall,word:cur.q.recall?cur.q.w.en:'',tiles:cur.q.recall?cur.t.map(t=>({ch:t.ch,used:t.used})):[],opts:cur.q.opts.map(o=>({ok:o.ok,tag:o.tag||''}))}};
 show();
 return{destroy(){alive=false;clearTimeout(nextT);hush();root.removeEventListener('click',onClick);document.removeEventListener('keydown',onKey);delete window.__rv}}}
