/* Fraction Bay, the quantity island's levels (אי הכמויות, ?part=1): the exercise as it looks on a test, the whole-number
   answer typed on the on-screen keypad. Exercises: js/mqdata.js (all ours, for the teacher's review).
   Wrong once: why (when the slip is a known one) or the first step. Wrong twice: the worked solution, then on.
   A missed exercise comes back once more later in the same level with new numbers (never more than three); the
   returns do not count for the stars. A wrong answer never ends the level. Loaded only when a level of the island is played. */
import {T,starsFor} from './data.js';
import {award,esc} from './state.js';
import * as ST from './state.js';
import {SND} from './audio.js';
import {hud,ico,confetti} from './ui.js';
import {mtext} from './mui.js';
import {qset,again,Q_COUNT} from './mqdata.js';

async function css(){if(document.querySelector('link[data-mq]'))return;const l=document.createElement('link');l.rel='stylesheet';l.href='css/mqty.css';l.dataset.mq='1';
 await new Promise(r=>{l.onload=l.onerror=r;document.head.appendChild(l);setTimeout(r,2000)})}

const MAX_BACK=3;

export async function start(host,cfg,api){
 await css();
 const base=qset(cfg.type,Q_COUNT[cfg.type]||6),N=base.length,q=[...base];
 const g={i:0,first:0,bad:0,hint:0,wrongNow:0,lock:0,back:0,review:[],ib:0,tag:0};
 let pos=0,alive=true,tries=0,shown=false,val='',nextT=0;
 window.__lv={kind:'qty',g,item:()=>q[pos],queue:()=>q,answer:()=>q[pos]&&q[pos].ans};
 host.innerHTML=`<div class="lv mlv sheet qty"><div id="hd"></div><div class="paper label"><p class="qn" id="qn"></p><p class="qtx" id="qtx"></p><p class="ask" id="ask"></p>
   <div class="eqrow" dir="ltr"><em>=</em><span class="ansbox" id="ab"></span></div>
   <div class="mfb" id="fb" role="status" aria-live="polite"></div></div>
  <div class="pad" id="pad">${[1,2,3,4,5,6,7,8,9].map(k=>`<button class="key" data-a="mkey" data-k="${k}">${k}</button>`).join('')}<button class="key kdel" data-a="mkey" data-k="del" aria-label="מחיקה">⌫</button><button class="key" data-a="mkey" data-k="0">0</button><button class="key kok" data-a="mkey" data-k="ok">בדיקה</button></div></div>`;
 const $=s=>host.querySelector(s),fb=$('#fb');
 const hudUp=()=>{$('#hd').innerHTML=hud({i:Math.min(g.i,N),n:N,st:starsFor(N-g.bad,N,g.hint),hint:g.hint})};
 const slot=()=>{$('#ab').innerHTML=`<span class="aslot aon${val?'':' aempty'}" aria-label="התשובה">${esc(val)||'&nbsp;'}</span>`};
 const say=(html,cls)=>{fb.className='mfb '+(cls?'m'+cls:'');fb.innerHTML=html};
 function round(){const p=q[pos];tries=0;shown=false;g.wrongNow=0;g.ib=g.tag=0;val='';
  $('#qn').textContent=p.retry?'עוד פעם, עם מספרים חדשים':`תרגיל ${g.i+1} מתוך ${N}`;
  const long=p.kind==='word'||p.kind==='whole';
  $('#qtx').className='qtx'+(long?' long':'');$('#qtx').innerHTML=mtext(p.kind==='one'||p.kind==='many'?p.ask:p.q);
  $('#ask').textContent=p.kind==='one'||p.kind==='many'?'כמה זה? כתבו את התשובה':'כתבו את התשובה';
  $('#ask').hidden=true;fb.className='mfb';fb.innerHTML='';$('#pad').classList.remove('off');slot();hudUp()}
 /* what the exercise leaves behind: for the stars, the review chips, the history and a returning exercise */
 function closeItem(p,solved){
  if(!p.retry){if(solved&&!g.wrongNow)g.first++;if(g.wrongNow)g.review.push({rv:mtext(p.short||p.q)})}
  if(typeof ST.recordAnswer==='function'&&p.skill)ST.recordAnswer('m:'+p.skill,{ok:!g.ib,tag:g.tag||undefined,mode:'r'});
  award(solved&&!g.wrongNow?T.ptsFirst:T.ptsLater);
  if(g.wrongNow&&!p.retry&&g.back<MAX_BACK){g.back++;q.push({...again(p),retry:1})}}
 function check(){const p=q[pos];
  if(!val)return say('<span class="mst">כתבו תשובה: לוחצים על המספרים</span>');
  const v=+val;
  if(v===p.ans){g.lock=1;SND.pop();closeItem(p,true);
   say(`<span class="mst"><b>נכון!</b></span><span class="mst">${mtext(p.steps.filter(x=>!x.startsWith('התשובה')).join('. '))}</span>`,'ok');confetti(undefined,undefined,24);
   return nextT=setTimeout(()=>{if(alive){g.lock=0;next()}},1500)}
  if(!g.wrongNow&&!p.retry){g.bad++}
  g.wrongNow++;g.ib=1;const known=p.alts.find(a=>a.v===v);if(known&&!g.tag)g.tag=known.tag;hudUp();SND.bad();tries++;
  if(tries<2)return say(`<span class="mst"><b>לא נכון.</b></span><span class="mst">${known?mtext(known.why):`רמז: ${mtext(p.hint||p.steps[0])}`}</span><span class="mst">אפשר לנסות שוב</span>`,'bad');
  shown=true;$('#pad').classList.add('off');closeItem(p,false);
  say(`<b>כך פותרים:</b>${p.steps.filter(s=>!s.startsWith('התשובה')).map(s=>`<span class="mst">${mtext(s)}</span>`).join('')}<span class="mst mres">${mtext('התשובה: '+p.ans)}</span><button class="btn green sm" data-a="mkey" data-k="ok"><span>הבא ${ico('next')}</span></button>`,'sol')}
 function next(){clearTimeout(nextT);const p=q[pos];if(!p.retry)g.i++;pos++;
  if(pos>=q.length){alive=false;return api.done({stars:starsFor(g.first,N,g.hint),first:g.first,total:N,hint:g.hint,review:g.review})}
  round()}
 function key(k){if(g.lock||!alive)return;
  if(shown){if(k==='ok')next();return}
  if(k==='del'){val=val.slice(0,-1);SND.tap();return slot()}
  if(k==='ok')return check();
  if(val.length>=3){SND.bad();return}
  val+=k;SND.tap();slot()}
 round();
 return{destroy(){alive=false;clearTimeout(nextT);delete window.__lv},
  hint(){if(shown||g.lock)return;const isNew=!g.hint;if(isNew){g.hint=1;hudUp()}const p=q[pos];say(`<b>רמז:</b> <span class="mst">${mtext(p.hint||p.steps[0])}</span>`,'hint');return isNew},
  key}}
