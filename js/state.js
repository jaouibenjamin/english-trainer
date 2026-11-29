/* State, class backend client (same contract as the classic trainer) and speech. */
import {WORDS,TEXTS,ISLANDS,T,levelKey} from './data.js';
import {clipOf,HAS_CLIPS} from './voice.js';
import {stretch} from './stretch.js';
import {voiceCtx,voiceOut,duck} from './audio.js';

import {api,forget,MODE as BACKEND} from './api.js';export {api};
import * as AP from './api.js';   // TRIAL is newer than the last ship: read through the namespace, with a fallback (tests/cache_mix.py)
export const TRIAL=AP.TRIAL??false;   // this device is on the new backend as a trial: the sign-in screen offers the way back   // the backend adapter; with today's config.js it makes the very same request this line used to make
/* 'supabase' mode (docs/PHASE4.md A): the new backend gets its own record on the device, never the Sheet's, which
   stays as it is for the way back. It belongs to one pupil of one class (S.who) and is never joined into another's. */
export const NEW=BACKEND==='supabase';
export const KEY=NEW?'wi-new-v1':'aam-unit1-v1';   // the Sheet's is shared with trainer.html so both keep one progress record
const SET_KEY='word-islands-settings-v1'; // device-only preferences
const blankG=()=>({st:{},ball:0,ob:{},plays:0});
export const blank=()=>({m:{st:{},plays:0},w:{},read:{},parts:[1,2,3,4,5],dir:'en-he',cnt:10,me:[],ct:3,ccnt:15,ctypes:['en-he','he-en','tobe'],pts:0,st:{},day:'',streak:0,u:null,lastC:'',g:blankG()});
export let S=blank();
function load(){try{Object.assign(S,JSON.parse(localStorage.getItem(KEY))||{})}catch(e){}fix()}
/* ---------- the learning history S.h (js/hist.js, docs/features/hist.md) ----------
   Recorded only on a device given the switch: ?hist=1 once (remembered), ?hist=0 to remove it. Without it the device
   loads nothing new and stores nothing new, and pack() is what it was, byte for byte; a record that already holds a
   history (the same pupil's other device has the switch) is carried along as it is, so no save of this device erases it.
   js/hist.js is loaded only then: with the switch, or once a record with a history is seen. */
const HON=(()=>{let q=null,on=false;try{q=new URLSearchParams(location.search).get('hist')}catch(e){}
 try{if(q==='1')localStorage.setItem('wi_hist','1');else if(q==='0')localStorage.removeItem('wi_hist');on=localStorage.getItem('wi_hist')==='1'}catch(e){on=q==='1'}
 /* review of #194, S2: the switch leaves the address, so a copied link never switches another device on (as ?new=1) */
 if(q!==null)try{const sp=new URLSearchParams(location.search);sp.delete('hist');const r=sp.toString();history.replaceState(history.state,'',location.pathname+(r?'?'+r:'')+location.hash)}catch(e){}
 return on})();
let H=null,hWait=null;const hPend=[];   // hPend: histories that came before js/hist.js did, each with the record (S) it is for
const isH=x=>!!x&&typeof x==='object'&&!Array.isArray(x);
function hLoad(){if(H||hWait)return;hWait=import('./hist.js').then(m=>{H=m;hReady()}).catch(()=>{hWait=null})}
function hReady(){
 if(gone)return;const before=sig(S);
 for(const p of hPend.splice(0))if(p.s===S&&typeof H.mergeHist==='function')S.h=H.mergeHist(S.h,p.h)||S.h;
 if(HON&&typeof H.migrateHist==='function')H.migrateHist(S);
 hTrim();
 if(sig(S)!==before){saveLocal();touch()}}
const hJoin=rh=>{if(!isH(rh))return;   // a record without a history (an old device's save) is nothing: this one is kept
 if(!isH(S.h)){S.h=JSON.parse(JSON.stringify(rh));hLoad();return}
 if(H&&typeof H.mergeHist==='function'){S.h=H.mergeHist(S.h,rh)||S.h;hTrim()}else{hPend.push({s:S,h:rh});hLoad()}};
/* review of #194, S4: the history kept on the device is the pruned one, the same that is saved; otherwise a device past
   the kept items would differ from the server's copy at every pull and save again each time */
function hTrim(){if(isH(S.h)&&H&&typeof H.pruneHist==='function')S.h=H.pruneHist(S.h)||S.h}
/* what is saved of the history, in at most room characters (S1: the whole record stays under HMAX); the device keeps
   what it saves. Without js/hist.js (not loaded yet) a carried history goes as it is if it fits. null: saved without. */
const HMAX=28000;
function hPack(room){
 if(H&&typeof H.fitHist==='function'){const p=H.fitHist(S.h,room);if(p)S.h=p;return p}
 return JSON.stringify(S.h).length<=room?S.h:null}
/* one answer of one item (PR-B wires the answer sites): key a content key (w:goal, x:pic:guitar, m:<skill>), never a
   name; o {ok, first, mode, tag}. Nothing without the switch. The caller saves, as it does today. */
export function recordAnswer(key,o){
 if(!HON||gone||!H||typeof H.recordHist!=='function'||typeof H.migrateHist!=='function')return;
 H.migrateHist(S);H.recordHist(S.h,key,o);hTrim()}
function fix(){if('h'in S&&!isH(S.h))delete S.h;   // a history that is not an object (an edited record) is not kept
 if(!S.g||typeof S.g!=='object')S.g=blankG();const g=S.g;if(!g.st||typeof g.st!=='object')g.st={};if(!g.ob||typeof g.ob!=='object')g.ob={};g.ball=+g.ball||0;g.plays=+g.plays||0;
 for(const k of['w','read','st'])if(!S[k]||typeof S[k]!=='object')S[k]={};S.pts=+S.pts||0;
 if(!S.m||typeof S.m!=='object')S.m={};if(!S.m.st||typeof S.m.st!=='object')S.m.st={};S.m.plays=+S.m.plays||0;capWrong(S.x)}   // m: the math world (Fraction Bay)
/* a mock-exam answer given wrong is kept for the pupil's own review screen (js/mock.js), at most ANS_MAX characters:
   a long typed answer could make the record bigger than the Sheet takes (30,000), and the Sheet then refuses every save
   of that pupil for good. Answers already saved longer are cut here, on load and after every join. */
const ANS_MAX=40;
function capWrong(x){if(!x||typeof x!=='object'||!Array.isArray(x.tries))return;
 for(const t of x.tries)if(t&&Array.isArray(t.wrong)&&t.wrong.some(w=>Array.isArray(w)&&typeof w[1]==='string'&&w[1].length>ANS_MAX))
  t.wrong=t.wrong.map(w=>Array.isArray(w)&&typeof w[1]==='string'&&w[1].length>ANS_MAX?[w[0],w[1].slice(0,ANS_MAX)]:w)}
load();
if(HON||S.h)hLoad();
let gone=false;   // K1 (review of #73): this tab gave the device to another pupil; it writes nothing of its pupil any more
export const saveLocal=()=>{if(gone)return;try{localStorage.setItem(KEY,JSON.stringify(S))}catch(e){}};
export const save=()=>{saveLocal();touch()};

export const SET={music:true,sfx:true,calm:false};   // help (word help and the slowly button) is absent until a device is given it (js/help.js). calm: the game's own "reduce motion" switch, for pupils who are sensitive to movement
try{Object.assign(SET,JSON.parse(localStorage.getItem(SET_KEY))||{})}catch(e){}
export const saveSet=()=>{try{localStorage.setItem(SET_KEY,JSON.stringify(SET))}catch(e){}};

/* ---------- class backend (Google Sheet via Apps Script) ---------- */
export const API=(window.API_URL||'').trim()||(NEW?'supabase':'');   // "a class backend is there": in 'supabase' mode also without a Sheet address
export const ERR={class:'קוד הכיתה לא נכון.',pin:'הקוד הסודי לא נכון. נסו שוב.',nouser:'לא מצאנו את השם הזה בכיתה. עוד לא נרשמתם?',taken:'השם הזה כבר רשום. לא אתם? הוסיפו אות אחת אחרי השם. זה אתם?',roster:'השם לא נמצא ברשימת הכיתה.\nכתבו את השם הפרטי, או בקשו מהמורה להוסיף אתכם.',locked:'יותר מדי ניסיונות.\nחכו 5 דקות ונסו שוב.',full:'הכיתה מלאה. פנו למורה.',input:'צריך קוד כיתה, שם באותיות\nוקוד סודי של 4 ספרות.',teacher:'קוד המורה לא נכון.',setup:'המערכת עוד לא הוגדרה.',net:'אין חיבור כרגע.\nבדקו את האינטרנט ונסו שוב.',server:'משהו השתבש בשרת. נסו שוב מאוחר יותר.',many:'השרת עמוס כרגע. נסו שוב בעוד כמה דקות.',signin:'צריך להיכנס שוב. ההתקדמות שלכם שמורה במכשיר.'};
/* a failed request (no connection) throws, as before. A server that answered with something that is not JSON (an Apps
   Script error page) gives {e:'server'}, so the pupil is not told to check an internet connection that works. */
// 'supabase': the code is never kept, so it is never sent again; the session does the rest
export const cred=()=>NEW?{c:S.u.c,n:S.u.n}:{c:S.u.c,n:S.u.n,p:S.u.p};
export const wordsKnown=()=>WORDS.filter(w=>w.p<6&&(S.w[w.en]||0)>=2).length;
/* the saved record. Without a history it is exactly what it always was; with one, h goes before k, in the room left */
const pack=()=>{const b={w:S.w,read:S.read,st:S.st,pts:S.pts,day:S.day,streak:S.streak,me:S.me,g:S.g,m:S.m,x:S.x},k={words:wordsKnown(),reads:TEXTS.filter(t=>S.read[t.id]===t.qs.length).length};
 if(!S.h)return{...b,k};
 const h=hPack(HMAX-JSON.stringify({...b,k}).length-5);return h?{...b,h,k}:{...b,k}};
let dirty=0,syncT=0,retryT=0,retryN=0,inflight=null,fatal=false;
const FATAL=['pin','nouser','class','input','big','setup','signin'];   // signin: 'supabase' only, the session is gone   // the server will never take this save: do not keep trying
/* ---------- is the class table up to date? ----------
   S.sync = {at: time of the last save the server took, err: why the last one was refused}. Kept on the device, never sent.
   A refusal for good (the class code changed, the pupil's name was edited in the sheet, the row was deleted) used to be
   silent: the device kept the points and the sheet never saw them. Now the pupil is asked to sign in again, and what this
   device earned is joined to the account they sign in to, when it is the same pupil (see auth). */
export const RELOGIN=['pin','nouser','class','signin'];
export const syncState=()=>S.sync||{};
export const needsRelogin=()=>!!(API&&S.u&&S.sync&&RELOGIN.includes(S.sync.err));
const onSync=()=>{try{dispatchEvent(new Event('sync'))}catch(e){}};
const synced=()=>{S.sync={at:Date.now()};saveLocal();onSync()};
const refused=e=>{S.sync={...(S.sync||{}),err:e||'net',errAt:Date.now()};saveLocal();onSync()};
function touch(){if(!API||!S.u||gone)return;dirty=1;clearTimeout(syncT);syncT=setTimeout(push,2500)}
/* resolves true when nothing is left to save. One save at a time; a save that failed is tried again by itself
   (5 s, 10 s, ... up to a minute) and as soon as the connection is back, not only at the pupil's next answer. */
export function push(){
 if(inflight)return inflight.then(()=>push());
 clearTimeout(syncT);clearTimeout(retryT);if(!dirty||!API||!S.u)return Promise.resolve(true);
 dirty=0;
 inflight=(async()=>{let r=null;try{r=await api('save',{...cred(),s:pack()})}catch(e){}
  inflight=null;
  if(r&&r.ok){retryN=0;fatal=false;synced();return true}
  dirty=1;fatal=!!(r&&FATAL.includes(r.e));refused(r&&r.e);
  if(!fatal)retryT=setTimeout(push,Math.min(60000,5000*2**retryN++));
  return false})();
 return inflight}
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='hidden')push()});
addEventListener('online',()=>{push()});
/* ---------- two devices, one pupil ----------
   The record on the server and the one on this device are joined so that nothing earned is ever lost:
   the higher star count of every level, the higher knowledge of every word, the higher points. */
const dnum=d=>{const p=String(d||'').split('-').map(Number);return p.length===3&&!p.some(isNaN)?p[0]*10000+p[1]*100+p[2]:0};
const sum=o=>Object.values(o||{}).reduce((a,v)=>a+(+v||0),0);
const sig=o=>[+o.pts||0,sum(o.g&&o.g.st),sum(o.m&&o.m.st),(o.x&&o.x.tries||[]).length,(o.x&&o.x.seen||[]).length,sum(o.w),sum(o.read),Object.keys(o.st||{}).length,o.day||''].join('|')+(isH(o.h)?'|h'+hSig(o.h):'');
/* the history's part of sig: how many items, answers, boxes and days; only for a record that has one */
const hSig=h=>{let c=0,t=0;for(const e of Object.values(isH(h.i)?h.i:{}))if(Array.isArray(e)){c++;t+=(+e[0]||0)+(+e[1]||0)*7+(+e[3]||0)*31+(+e[5]||0)*131}return c+':'+t};
function merge(r){
 const mx=(a,b)=>{for(const k in b||{})if((+b[k]||0)>(+a[k]||0))a[k]=+b[k]};
 mx(S.w,r.w);mx(S.read,r.read);
 if(r.g&&typeof r.g==='object'){mx(S.g.st,r.g.st);Object.assign(S.g.ob,r.g.ob||{});S.g.plays=Math.max(S.g.plays,+r.g.plays||0)}
 /* mock exam: every finished paper is kept, whichever device it was taken on */
 if(r.x&&typeof r.x==='object'){if(!S.x||typeof S.x!=='object')S.x={};const a=Array.isArray(S.x.tries)?S.x.tries:[],b=Array.isArray(r.x.tries)?r.x.tries:[],at=new Set(a.map(t=>t.at));
  S.x.tries=[...a,...b.filter(t=>t&&!at.has(t.at))].sort((p,q)=>p.at-q.at).slice(-20);S.x.prac=Object.assign({},r.x.prac||{},S.x.prac||{});for(const k in r.x.prac||{})S.x.prac[k]=Math.max(+S.x.prac[k]||0,+r.x.prac[k]||0);
  S.x.seen=[...new Set([...(S.x.seen||[]),...(r.x.seen||[])])].slice(-400)}
 if(r.m&&typeof r.m==='object'){if(!S.m||typeof S.m!=='object')S.m={st:{},plays:0};if(!S.m.st)S.m.st={};mx(S.m.st,r.m.st);S.m.plays=Math.max(+S.m.plays||0,+r.m.plays||0)}
 for(const k in r.st||{}){const a=S.st[k],b=r.st[k];if(Array.isArray(b)&&(!a||(+b[0]||0)>(+a[0]||0)))S.st[k]=b}
 S.pts=Math.max(S.pts,+r.pts||0);
 const dl=dnum(S.day),dr=dnum(r.day);if(dr>dl){S.day=r.day;S.streak=+r.streak||0}else if(dr===dl)S.streak=Math.max(+S.streak||0,+r.streak||0)
 hJoin(r.h)}
/* fetch the pupil's record and join it with this device's; resolves true when this device learned something new */
let pullAt=0;
export async function pull(){
 if(!API||!S.u||Date.now()-pullAt<60000)return false;pullAt=Date.now();
 const u=S.u;let r;try{r=await api(NEW?'record':'login',cred())}catch(e){return false}
 if(r&&!r.ok&&S.u===u&&FATAL.includes(r.e)){fatal=true;refused(r.e);return true}   // the account no longer takes this device's progress: ask to sign in again
 if(!r||!r.ok||S.u!==u)return false;
 if(S.sync&&S.sync.err&&RELOGIN.includes(S.sync.err)){S.sync={at:Date.now()};onSync()}
 const rs=r.s||{},before=sig(S);merge(rs);fix();saveLocal();
 if(sig(S)!==sig(rs))touch();
 return sig(S)!==before}
export async function auth(mode,c,n,p){
 if(NEW){const r=await enter(mode,{c,n,code:p});return r.ok?null:ERR[r.e]||ERR.net}
 let r;try{r=await api(mode,{c,n,p})}catch(e){r={e:'net'}}
 if(!r.ok)return ERR[r.e]||ERR.net;
 newPin=r.newpin?p:'';   // the code was reset: these digits are the pupil's new code
 const o=S,mine=o.u?{n:o.u.n,s:pack()}:o.stash||null;
 S=Object.assign(blank(),{parts:o.parts,dir:o.dir,cnt:o.cnt,ct:o.ct,ccnt:o.ccnt,ctypes:o.ctypes},r.s||{},{u:{c,n,p},lastC:c});delete S.k;delete S.stash;delete S.sync;fix();dirty=0;fatal=false;pullAt=Date.now();
 /* the same pupil signing in again (same name, or the same first name after the sheet was tidied): nothing this device
    earned is lost. Someone else signing in on a shared device does not get it; it waits on the device for its owner. */
 if(mine&&sameKid(mine.n,n)){const before=sig(r.s||{});merge(mine.s);fix();if(sig(S)!==before)touch()}
 else if(mine&&hasProgress(mine.s))S.stash=mine;
 S.sync={at:Date.now()};saveLocal();onSync();return null}
/* ---------- 'supabase': the one call of the sign-in screens (the seam with step 5, in the PR) ----------
   kind: 'register' {c,n,code,pics}, 'login' {c,n,code}, 'recover' {c,n,newCode,newPics, pics or otc}.
   Resolves {ok:true}, or {ok:false,e,wait?,by?,help?} with the server's word for what went wrong; never throws.
   The device's record is this pupil's of this class only: another pupil's, or the same name in another class, or a
   record whose pupil is unknown, is dropped before anything is joined (docs/PHASE4.md A). */
const sameWho=(a,b)=>!!(a&&b&&a.p&&a.c&&a.p===b.p&&a.c===b.c);
/* 'supabase': unsaved play put aside, one place per pupil of a class (review of #111: one slot let a second pupil's
   overwrite the first's), at most ASIDE of them, the oldest dropped first; each {n, s, who, at} */
const ASIDE=4;
const asideOf=o=>[...(Array.isArray(o.aside)?o.aside:[]),...(o.stash&&o.stash.who?[o.stash]:[])].filter(x=>x&&x.who&&x.s);
function putAside(list,x){if(!x||!x.who||!hasProgress(x.s))return list;
 const l=list.filter(y=>!sameWho(y.who,x.who));l.push({n:x.n,s:x.s,who:x.who,at:Date.now()});
 return l.sort((a,b)=>(a.at||0)-(b.at||0)).slice(-ASIDE)}
export async function enter(kind,f){
 if(!NEW)return{ok:false,e:'mode'};
 f=f||{};const c=String(f.c||'').trim(),n=String(f.n||'').trim().replace(/\s+/g,' ');
 const d=kind==='register'?{c,n,p:f.code,pics:f.pics}:kind==='login'?{c,n,p:f.code}:kind==='recover'?{c,n,np:f.newCode,npics:f.newPics,...(f.otc!==undefined?{otc:f.otc}:{pics:f.pics})}:null;
 if(!d)return{ok:false,e:'input'};
 let r;try{r=await api(kind,d)}catch(e){r={ok:false,e:'net'}}
 if(!r||!r.ok)return r&&r.e?r:{ok:false,e:'net'};
 const o=S,who=r.who||null;
 /* B1 (review of #111): who could not be read: nothing may be joined or put aside on a guess, so the sign-in does not
    count; the new session is let go and the device keeps everything as it was (the pupil tries again) */
 if(!who){forget(false);return{ok:false,e:'net'}}
 /* what this device played and did not save yet: the signed-in pupil's (o.u), and what was put aside for each pupil */
 const cur=o.u&&hasProgress(pack())?{n:o.u.n,s:pack(),who:o.who||null}:null;
 let aside=asideOf(o);
 const mine=[...(cur&&sameWho(cur.who,who)?[cur]:[]),...aside.filter(x=>sameWho(x.who,who))];
 aside=aside.filter(x=>!sameWho(x.who,who));
 S=Object.assign(blank(),{parts:o.parts,dir:o.dir,cnt:o.cnt,ct:o.ct,ccnt:o.ccnt,ctypes:o.ctypes},r.s||{},{u:{c,n:r.name||n},who,lastC:c});
 delete S.k;delete S.stash;delete S.sync;fix();dirty=0;fatal=false;pullAt=Date.now();
 if(mine.length){const before=sig(r.s||{});for(const x of mine)merge(x.s);fix();if(sig(S)!==before)touch()}   // this pupil's own: joined
 /* another pupil's or another class's: kept aside for them, never joined into this one (as in Sheet mode); joined
    when that pupil of that class signs in on this device again */
 if(cur&&!sameWho(cur.who,who))aside=putAside(aside,cur);
 if(aside.length)S.aside=aside;
 S.sync={at:Date.now()};saveLocal();onSync();return{ok:true}}
let newPin='';
export const takeNewPin=()=>{const p=newPin;newPin='';return p};
const norm=x=>String(x||'').trim().replace(/\s+/g,' ');
export const sameKid=(a,b)=>{a=norm(a);b=norm(b);return!!a&&(a===b||a.split(' ')[0]===b.split(' ')[0])};
const hasProgress=s=>!!s&&((+s.pts||0)>0);
/* sign in again after a refusal: what this device earned is put aside and joined in when the same pupil signs in */
export function relogin(){const u=S.u;if(!u)return null;forget(false);if(NEW){S.aside=putAside(asideOf(S),{n:u.n,s:pack(),who:S.who||null});delete S.stash}else S.stash={n:u.n,s:pack()};clearTimeout(syncT);clearTimeout(retryT);const e=(S.sync&&S.sync.err)||'';S.u=null;dirty=0;fatal=false;delete S.sync;saveLocal();onSync();return{c:u.c,n:u.n,e}}
/* resolves false, and keeps the pupil signed in, while progress is still waiting to be saved (no connection):
   signing out would erase it. A record the server refuses for good (the teacher removed the pupil) does not hold anyone back. */
export async function logout(){const ok=await push();if(!ok&&!fatal)return false;
 forget(true);   // the backend adapter forgets this pupil's session on the device (and revokes it, when there is one)
 clearTimeout(syncT);clearTimeout(retryT);const c=S.lastC,keep=fatal&&hasProgress(pack())?{n:S.u.n,s:pack()}:S.stash||null;   // a refused record is not thrown away: it waits for its owner to sign in
 if(NEW){const a=putAside(asideOf(S),fatal&&hasProgress(pack())?{n:S.u.n,s:pack(),who:S.who||null}:null);   // 'supabase': kept for this pupil of this class only
  S=Object.assign(blank(),{lastC:c},a.length?{aside:a}:{})}
 else S=Object.assign(blank(),{lastC:c},keep?{stash:keep}:{});
 dirty=0;fatal=false;saveLocal();onSync();return true}

/* D1 (review of #63): another pupil signed in in another tab of this device, so the backend adapter stopped copying
   this tab. The last save goes to the Sheet first; then a calm message, and the page reloads (to show the device's
   pupil) only when the child taps, never under a child mid-level. Only with the Supabase copy on: with the Sheet alone
   (today) nothing listens. The words are ours, for the teacher's review. */
if(BACKEND!=='sheet')addEventListener('wi-displaced',e=>{e.preventDefault();displacedScreen(e.detail&&e.detail.ready)});
function displacedScreen(ready){
 if(gone)return;
 /* the last save of this tab's pupil goes to the Sheet now; after it nothing of that pupil is written on the device
    again (K1): the device's record is the other pupil's, and the reload must show them, not take the device back */
 const last=push();gone=true;
 const done=Promise.all([Promise.race([last.catch(()=>{}),new Promise(r=>setTimeout(r,8000))]),ready||null]);
 const d=document.createElement('div'),p=document.createElement('p'),b=document.createElement('button');
 d.id='wi-displaced';d.dir='rtl';d.setAttribute('role','alertdialog');d.setAttribute('aria-modal','true');d.setAttribute('aria-label','מישהו אחר נכנס במכשיר הזה');
 d.style.cssText='position:fixed;inset:0;z-index:1000;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:24px;padding:24px;background:var(--paper,#fff4de);color:var(--ink,#5a4534);text-align:center';
 p.textContent='מישהו אחר נכנס במכשיר הזה';p.style.cssText='margin:0;font-size:22px;font-weight:700;line-height:1.4';
 b.type='button';b.textContent='המשך';
 b.style.cssText='min-width:160px;min-height:56px;padding:12px 32px;border:0;border-radius:16px;background:var(--ink,#5a4534);color:var(--paper,#fff4de);font:inherit;font-size:20px;font-weight:700';
 b.addEventListener('click',()=>{b.disabled=true;done.then(()=>location.reload(),()=>location.reload())});
 d.append(p,b);
 for(const c of Array.from(document.body.children||[]))if(c!==d){try{c.inert=true;c.setAttribute('inert','')}catch(e){}}   // the game behind it takes no tap, key or focus
 document.body.appendChild(d);try{b.focus()}catch(e){}}

/* ---------- points, streak, word knowledge ---------- */
const dstr=d=>d.getFullYear()+'-'+(d.getMonth()+1)+'-'+d.getDate();
export function award(n){const t=dstr(new Date());if(S.day!==t){const y=new Date();y.setDate(y.getDate()-1);S.streak=S.day===dstr(y)?(S.streak||0)+1:1;S.day=t;S.pts+=T.ptsDay}S.pts+=Math.max(0,n|0);save()}
/* same bookkeeping as the trainer: S.w = knowledge 0..3, S.st = [tries, wrong] feeds the teacher's "hardest words" */
export function mark(w,ok){S.w[w.en]=ok?Math.min(3,(S.w[w.en]||0)+1):0;const t=S.st[w.en]||[0,0];S.st[w.en]=[t[0]+1,t[1]+(ok?0:1)];recordAnswer('w:'+w.en,{ok});award(ok?T.ptsFirst:T.ptsLater)}

/* ---------- stars and unlocks ---------- */
export const starsOf=(isl,type)=>S.g.st[levelKey(isl,type)]||0;
export const islandStars=i=>i.levels.reduce((a,[t])=>a+starsOf(i.id,t),0);
export const totalStars=()=>ISLANDS.reduce((a,i)=>a+islandStars(i),0);
export const isOpen=i=>totalStars()>=i.need;
export function setStars(isl,type,n){const k=levelKey(isl,type),before=totalStars(),was=ISLANDS.filter(isOpen).map(i=>i.id);
 if(n>(S.g.st[k]||0))S.g.st[k]=n;S.g.plays++;award(n*T.ptsStar);
 return{gained:totalStars()-before,opened:ISLANDS.filter(i=>isOpen(i)&&!was.includes(i.id))}}

/* ---------- speech: the recorded voice first (js/voice.js), the browser's own voice as the fallback ---------- */
const SYNTH='speechSynthesis' in window&&'SpeechSynthesisUtterance' in window;
export const TTS=SYNTH||HAS_CLIPS;   // "this device can speak": true wherever clips exist, even with no speech engine
let voice=null;
function pickVoice(){try{const vs=speechSynthesis.getVoices();voice=vs.find(v=>/en[-_]US/i.test(v.lang)&&/samantha|google us|aria|jenny/i.test(v.name))||vs.find(v=>/en[-_]US/i.test(v.lang))||vs.find(v=>/^en/i.test(v.lang))||null}catch(e){}}
if(SYNTH){pickVoice();try{speechSynthesis.addEventListener('voiceschanged',pickVoice)}catch(e){}}
/* browser voice; resolves true if it really started speaking (with wait: when it finished), false if it could not */
function synth(text,rate,wait){return new Promise(res=>{
 if(!SYNTH)return res(false);
 try{speechSynthesis.cancel();if(!voice)pickVoice();
  const u=new SpeechSynthesisUtterance(text);u.lang='en-US';if(voice)u.voice=voice;u.rate=rate||T.ttsRate;
  let done=0;const fin=v=>{if(!done){done=1;res(v)}};
  let begun=0;u.onstart=()=>{begun=1;if(!wait)fin(true)};u.onend=()=>fin(true);u.onerror=()=>fin(false);
  /* slow engines (Android cold start) may need a moment: only give up if nothing is speaking or queued */
  setTimeout(()=>{let busy=false;try{busy=speechSynthesis.speaking||speechSynthesis.pending}catch(e){}if(wait&&(busy||begun))return;if(busy)setTimeout(()=>fin(true),1500);else fin(false)},1600);
  if(wait)setTimeout(()=>fin(true),8000+text.length*150);   // some engines never report the end
  speechSynthesis.speak(u)}catch(e){res(false)}})}
const synthStop=()=>{if(SYNTH)try{speechSynthesis.cancel()}catch(e){}};

/* ---------- recorded clips ----------
   A clip is {url,s,e}: the file and the stretch of it that holds the words (seconds, from js/voice.js).
   Main path: Web Audio. The file is fetched and decoded once, the stretch is cut out with a little air around it,
   levelled, cached, and scheduled a moment ahead on the game's own (already running) audio context with short fades,
   so a phone does not swallow the first sounds of a word. Fallback: one shared <audio> element, then the browser voice. */
const LEAD=.03,TAIL=.08,FADE_IN=.012,FADE_OUT=.04,AHEAD=.08,LOAD_MS=3000,CAP=60;
const BUF=new Map();   // url -> Promise<AudioBuffer|null>, least recently used first
const wait=ms=>new Promise(r=>setTimeout(r,ms));
/* cut [s-LEAD, e+TAIL] out of the decoded file and bring its peak to a common level */
function cut(ctx,full,c){const sr=full.sampleRate,D=full.duration,a=Math.max(0,(c.s||0)-LEAD),b=Math.min(D,(c.e>c.s?c.e:D)+TAIL),
  i0=Math.floor(a*sr),n=Math.max(1,Math.min(full.length-i0,Math.ceil((b-a)*sr))),out=ctx.createBuffer(1,n,sr),o=out.getChannelData(0),ch=full.numberOfChannels;
 for(let k=0;k<ch;k++){const d=full.getChannelData(k);for(let i=0;i<n;i++)o[i]+=d[i0+i]/ch}
 let pk=0;for(let i=0;i<n;i++){const v=o[i]<0?-o[i]:o[i];if(v>pk)pk=v}
 if(pk>.01){const g=Math.min(3,.7/pk);for(let i=0;i<n;i++)o[i]*=g}
 return out}
let active=0;const queue=[];
function pump(){while(active<3&&queue.length){const job=queue.shift();active++;job().then(()=>{active--;pump();quiet()})}}
/* clipsQuiet(): resolves once every clip asked for so far has arrived (or failed): nothing waiting, nothing loading.
   main.js waits for it before fetching anything for later (the result screen's background), so the voice of the
   level never shares a slow line with it. */
let calm=[];function quiet(){if(!active&&!queue.length&&calm.length){const w=calm;calm=[];w.forEach(f=>f())}}
export const clipsQuiet=()=>new Promise(r=>{calm.push(r);quiet()});
/* fetch + decode + cut, at most three downloads at a time; a clip asked for again moves to the front of the cache */
function loadClip(c,urgent){let p=BUF.get(c.url);if(p){BUF.delete(c.url);BUF.set(c.url,p);if(urgent&&p.jump)p.jump();return p}
 const ctx=voiceCtx();if(!ctx||!window.fetch)return Promise.resolve(null);
 let go;p=new Promise(res=>{let begun=0;
  const run=()=>{if(begun)return Promise.resolve();begun=1;
   return fetch(c.url,{mode:'cors'}).then(r=>{if(!r.ok)throw 0;return r.arrayBuffer()})
    .then(ab=>new Promise((ok,no)=>{const q=ctx.decodeAudioData(ab,ok,no);if(q&&q.catch)q.catch(no)}))
    .then(full=>{const b=cut(ctx,full,c);b.clip=c;res(b)},()=>{if(BUF.get(c.url)===p)BUF.delete(c.url);res(null)})};
  go=run;queue.push(run)});
 p.jump=()=>{const i=queue.indexOf(go);if(i>=0){queue.splice(i,1);active++;go().then(()=>{active--;pump();quiet()})}};   // the word needed now does not wait in line
 BUF.set(c.url,p);for(const k of BUF.keys()){if(BUF.size<=CAP)break;BUF.delete(k)}
 if(urgent)p.jump();else pump();return p}
/* the "slowly" button: the same recorded clip at SLOW of its pace and at its own pitch (js/stretch.js), made once per clip */
export const SLOW=.75;
const SLOWBUF=new WeakMap();
function slowOf(buf){let b=SLOWBUF.get(buf);if(b)return b;
 try{const ctx=voiceCtx(),y=stretch(buf.getChannelData(0),buf.sampleRate,SLOW);b=ctx.createBuffer(1,y.length,buf.sampleRate);b.getChannelData(0).set(y);b.clip=buf.clip;b.slow=SLOW;SLOWBUF.set(buf,b);return b}catch(e){return buf}}
let stopClip=null,seq=0,misses=0,retryAt=0;
/* 'end' = played to the end, 'stop' = hushed or replaced by newer speech, 'fail' = could not play */
function playBuf(buf){return new Promise(res=>{
 const ctx=voiceCtx(),out=voiceOut();if(!ctx||!out||ctx.state!=='running')return res('fail');
 if(stopClip)stopClip();
 let src,g;const d=buf.duration,fi=Math.min(FADE_IN,d/4),fo=Math.min(FADE_OUT,d/4),t0=ctx.currentTime+AHEAD;
 try{src=ctx.createBufferSource();g=ctx.createGain();src.buffer=buf;
  g.gain.setValueAtTime(0,t0);g.gain.linearRampToValueAtTime(1,t0+fi);g.gain.setValueAtTime(1,t0+d-fo);g.gain.linearRampToValueAtTime(0,t0+d);
  src.connect(g);g.connect(out)}catch(e){return res('fail')}
 let done=0,t=0;
 const fin=v=>{if(done)return;done=1;clearTimeout(t);src.onended=null;if(stopClip===stop)stopClip=null;duck(false);
   if(v!=='end')try{const n=ctx.currentTime;g.gain.cancelScheduledValues(n);g.gain.setTargetAtTime(0,n,.008);src.stop(n+.06)}catch(e){}
   res(v)},stop=()=>fin('stop');
 stopClip=stop;src.onended=()=>fin('end');t=setTimeout(()=>fin('end'),(AHEAD+d)*1000+300);   // a frozen context must not hold a level
 try{duck(true);src.start(t0)}catch(e){fin('fail')}})}
/* the old way, kept as the fallback: one <audio> element (iOS only lets an element play freely once it has played inside a gesture) */
const SILENCE='data:audio/wav;base64,UklGRkQAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YSAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA==';
const START_MS=2500;   // a clip that has not started by then is given up and the browser voice speaks instead
let player=null,audioOpen=0;
function getPlayer(){if(!player){player=new Audio();player.preload='auto';player.playsInline=true;player.setAttribute('playsinline','')}return player}
function playEl(c,rate=1){return new Promise(res=>{
 if(stopClip)stopClip();
 let a;try{a=getPlayer()}catch(e){return res('fail')}
 const from=Math.max(0,(c.s||0)-LEAD),to=c.e>c.s?c.e+TAIL:0;
 let done=0,t=0;
 const fin=v=>{if(done)return;done=1;clearTimeout(t);a.removeEventListener('ended',onEnd);a.removeEventListener('error',onErr);a.removeEventListener('playing',onPlay);a.removeEventListener('timeupdate',onTime);
   if(stopClip===stop)stopClip=null;if(v!=='end'||to)try{a.pause()}catch(e){}res(v)},
  onEnd=()=>fin('end'),onErr=()=>fin('fail'),stop=()=>fin('stop'),onTime=()=>{if(to&&a.currentTime>=to)fin('end')},
  /* once it plays, only a stalled stream can keep the end away: do not let a level wait for ever */
  onPlay=()=>{audioOpen=1;clearTimeout(t);t=setTimeout(()=>fin('end'),((to?to-from:isFinite(a.duration)&&a.duration>0?a.duration:20)/rate+4)*1000)};
 stopClip=stop;a.addEventListener('ended',onEnd);a.addEventListener('error',onErr);a.addEventListener('playing',onPlay);a.addEventListener('timeupdate',onTime);
 t=setTimeout(()=>fin('fail'),START_MS);
 try{a.src=c.url+(to?'#t='+from.toFixed(2)+','+to.toFixed(2):'');
  /* slowly: the element keeps the pitch by itself; the pace is set after the source (a new source resets it), and back to normal for the next clip */
  if(rate!==1||a.playbackRate!==1){a.preservesPitch=a.webkitPreservesPitch=a.mozPreservesPitch=true;a.defaultPlaybackRate=rate;a.playbackRate=rate}
  const p=a.play();if(p&&p.catch)p.catch(()=>fin('fail'))}catch(e){fin('fail')}})}
/* Web Audio first; if the clip cannot be fetched or decoded within 3 s, or the context is not running, the <audio> element */
async function playClip(c,my,slow){
 if(stopClip)stopClip();
 const ctx=voiceCtx();
 if(ctx){
  if(ctx.state!=='running')await Promise.race([ctx.resume().catch(()=>{}),wait(400)]);
  if(my===seq&&ctx.state==='running'){
   const buf=await Promise.race([loadClip(c,true),wait(LOAD_MS).then(()=>null)]);
   if(my!==seq)return 'stop';
   if(buf){const r=await playBuf(slow?slowOf(buf):buf);if(r!=='fail')return r}}}
 if(my!==seq)return 'stop';
 return playEl(c,slow?SLOW:1)}
/* after two clips in a row could not play (offline, storage gone) go straight to the browser voice for a while */
const clipFor=text=>misses>=2&&Date.now()<retryAt?null:clipOf(text);
const missed=()=>{misses++;retryAt=Date.now()+30000};
/* speak one text. Resolves true when it was spoken (a clip: when it ended or was interrupted; browser voice: when it started),
   false if this device could not say it (used by the listening level). */
/* the opening film (js/intro.js, design flag only) holds the voice while it is open: what a screen behind it says waits
   until it closes (a newer say or hush() in between drops it). Without the flag html never has the class. */
const held=()=>document.documentElement.classList.contains('wi-intro-open');
const unheld=()=>new Promise(r=>addEventListener('wi-intro-closed',r,{once:true}));
export async function say(text,rate,slow){const my=++seq;
 if(held()){await unheld();if(my!==seq)return true}
 const c=clipFor(text);
 if(slow&&!c){if(stopClip)stopClip();return false}   // slowly is for recorded clips only, never the browser voice
 if(c){synthStop();const r=await playClip(c,my,slow);if(r==='end'){misses=0;return true}if(r==='stop')return true;missed();
  if(slow)return false}   // a slow replay that failed stays silent: slowly is the recorded voice or nothing, never the browser voice
 else if(stopClip)stopClip();
 return synth(text,rate)}
/* speak several texts in order with a short breath between them ("read to me"); hush() or any newer speech stops it.
   A part without a clip (or whose clip fails) is read by the browser voice, then the clips carry on. */
export async function sayAll(parts,rate,gap=380,slow){const my=++seq;if(stopClip)stopClip();synthStop();
 if(held()){await unheld();if(my!==seq)return true}
 for(const part of parts){
  const c=clipFor(part);let r=c?await playClip(c,my,slow):'none';
  if(my!==seq||r==='stop')return true;
  if(r==='fail')missed();else if(r==='end')misses=0;
  if(r!=='end'&&!slow){await synth(part,rate,true);if(my!==seq)return true}
  await wait(gap);if(my!==seq)return true}
 return true}
export function hush(){seq++;if(stopClip)stopClip();synthStop()}
/* fetch and decode a level's clips ahead of time, in the order given */
export function warm(texts){for(const x of texts){const c=clipOf(x);if(c)loadClip(c)}}
/* resolves when the clip of this text is decoded and ready to play at once, or after ms (also when it has no clip) */
export function ready(text,ms=LOAD_MS){const c=clipFor(text);if(!c||!voiceCtx())return Promise.resolve(false);
 return Promise.race([loadClip(c,true).then(b=>!!b),wait(ms).then(()=>false)])}
/* first gesture: wake the speech engine and let the shared <audio> element play (iOS needs both inside a gesture);
   the audio context itself is resumed by unlock() in js/audio.js in the same gesture */
let synthOpen=0;
export function unlockTTS(){
 if(SYNTH&&!synthOpen){synthOpen=1;try{const u=new SpeechSynthesisUtterance(' ');u.volume=0;u.lang='en-US';speechSynthesis.speak(u)}catch(e){}}
 if(HAS_CLIPS&&!audioOpen&&!stopClip)try{const a=getPlayer();a.src=SILENCE;const p=a.play();if(p&&p.then)p.then(()=>{audioOpen=1},()=>{});else audioOpen=1}catch(e){}}

export const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const shuffle=a=>{a=[...a];for(let i=a.length-1;i>0;i--){const j=Math.random()*(i+1)|0;[a[i],a[j]]=[a[j],a[i]]}return a};
/* weakest words first, with a little shuffle inside equal knowledge */
export const weakest=(ws,n)=>shuffle(ws).sort((a,b)=>(S.w[a.en]||0)-(S.w[b.en]||0)).slice(0,n);
export const reduced=()=>SET.calm||matchMedia('(prefers-reduced-motion:reduce)').matches;
export const applyCalm=()=>document.documentElement.classList.toggle('calm',!!SET.calm);
applyCalm();
/* is there a recorded clip for this text? (the slowly button shows only then) */
export const hasClip=text=>!!clipFor(text);   // false too while the recordings are out of reach (two misses in a row): the slowly button hides until they are back
