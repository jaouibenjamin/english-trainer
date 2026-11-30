/* The per-item learning history S.h (docs/LEARNING.md, G1; docs/features/hist.md). No DOM, no storage, no request:
   plain functions on a history object, so tests/hist_check.mjs runs them in node. js/state.js loads this file only on
   a device given the switch ?hist=1, or for a record that already holds a history.

   S.h = {v: 1, i: {key: [box, last, dueIn, okDays, okAgo, n, wrong]}, mx: {tag: [count, lastDay]}}
     key     a content key, never a name: w:<english word> (as S.w), x:<mock or runner item> (xdata.js k), m:<math skill>
     box     0..5, the Leitner box; IV[box] days until the item is due again after a right answer
     last    the day it was last answered; dueIn: it is due on day last+dueIn; okDays: on how many different days it
             was answered right the first time; okAgo: the last such day was last-okAgo (-1: never); n: answers;
             wrong: answers not right the first time. Offsets, not days, keep the record small (tests/hist_check.mjs).
     item(h, key) gives the days themselves: [box, last, due, okDays, lastOk, n, wrong].
     mx      a fraction-mistake tag (G4, PR-E): how often, and the last day
   Days are dayNo(): whole days since 2026-01-01 on the device's own calendar (summer time changes nothing).

   merge: per item, the larger entry in one total order (last, then n, then the other fields), so joining two devices'
   histories gives the same result in any order and joining one with itself changes nothing. A box can go down (a
   wrong answer), but a merge never loses an answer the other side has. */

/* ---------- the settings, in one place (docs/LEARNING.md "Defaults"; the owner may change any of them) ---------- */
export const V=1;                       // the history's format
export const IV=[0,1,3,7,14,30];        // days until due again, by box
export const DROP=2;                    // a wrong answer: this many boxes down, never below 0
export const MASTER_BOX=3,MASTER_DAYS=2,CHOICE_MAX=2;   // mastered: at box 3 or more, answered right on 2 different days or more
export const CAP=999;                   // n, wrong, okDays and mx counts stop here
export const KEEP_X=100;                // x: (and any other subject): the most recently answered ones kept
export const KEEP_WM=160;               // w: and m: are all kept; this cap only stops an edited record from growing
export const MX_DAYS=60;                // a mistake tag not seen for this many days is dropped
export const SPREAD=5;                  // migration: the first reviews spread over this many days
export const REVIEW_MAX=10;             // the daily review (PR-C): at most this many items

const D0=Date.UTC(2026,0,1),NEVER=-1,DMAX=99999;
const B=0,L=1,DI=2,OK=3,OA=4,N=5,W=6;
/* the day number of a date on the device's calendar: Date.UTC of its local year, month and day, so a 23- or 25-hour
   day (summer time) is still one day */
export const dayNo=(d=new Date())=>Math.round((Date.UTC(d.getFullYear(),d.getMonth(),d.getDate())-D0)/864e5);
export const blankHist=()=>({v:V,i:{},mx:{}});

const obj=x=>x&&typeof x==='object'&&!Array.isArray(x)?x:{};
/* own keys only: a tag such as 'constructor' must never read what every object inherits (docs/LESSONS.md 19) */
const own=(o,k)=>Object.prototype.hasOwnProperty.call(o,k);
const int=(x,lo,hi)=>{x=Math.round(+x);return Number.isFinite(x)?Math.max(lo,Math.min(hi,x)):null};
/* a content key: a short lowercase subject, a colon, then up to 40 characters with no control character */
const KEYRE=/^[a-z]{1,3}:[^\u0000-\u001f\u007f]{1,40}$/;
export const okKey=k=>typeof k==='string'&&KEYRE.test(k);
const TAGRE=/^[a-z0-9-]{1,32}$/;
const wm=k=>k.startsWith('w:')||k.startsWith('m:');
/* an entry as it may be stored, or null when it cannot be read: every field a whole number in its range */
function clean(e){
 if(!Array.isArray(e)||e.length<7)return null;
 const r=[int(e[B],0,IV.length-1),int(e[L],NEVER,DMAX),int(e[DI],0,DMAX),int(e[OK],0,CAP),int(e[OA],NEVER,DMAX),int(e[N],0,CAP),int(e[W],0,CAP)];
 return r.includes(null)?null:r}
function cleanMx(e){if(!Array.isArray(e)||e.length<2)return null;const r=[int(e[0],0,CAP),int(e[1],NEVER,DMAX)];return r.includes(null)?null:r}
/* the total order of the merge: the later last day, then more answers, then field by field (a tie-break that makes the
   order total, so a merge never depends on which side came first) */
function cmp(a,b){if(a[L]!==b[L])return a[L]-b[L];if(a[N]!==b[N])return a[N]-b[N];for(let j=0;j<7;j++)if(a[j]!==b[j])return a[j]-b[j];return 0}
const later=(a,b)=>!a?b:!b?a:cmp(a,b)>=0?a:b;
const sorted=o=>{const r={};for(const k of Object.keys(o).sort())r[k]=o[k];return r};
/* a usable history, or null; a newer format than this file knows (v > V) is left to the code that knows it */
const valid=h=>h&&typeof h==='object'&&!Array.isArray(h)&&Number.isInteger(+h.v)&&+h.v>=1;
const newer=h=>valid(h)&&+h.v>V;

/* ---------- answers ---------- */
/* one answer of one item on day `day`. o.ok: right; o.first: right at the first try (a right answer after a mistake
   keeps the box); o.mode: 'r' recall (typed, letter tiles); anything else is a choice, which climbs to CHOICE_MAX at most (never lowers a box); o.tag: a mistake tag (G4).
   A right first answer climbs one box only on a new day (or from box 0): two right answers in one sitting are not two
   days. A wrong one goes DROP boxes down and is due today. A clock set back is taken as the last day seen.
   Changes h in place; returns the entry, or null when nothing was recorded (a bad key, a newer format). */
export function recordHist(h,key,o,day=dayNo()){
 if(!valid(h)||newer(h)||!okKey(key))return null;
 o=obj(o);if(!h.i||typeof h.i!=='object'||Array.isArray(h.i))h.i={};
 const ok=!!o.ok,first=ok&&o.first!==false;
 let[box,last,due,okd,lo,n,w]=abs(clean(h.i[key])||[0,NEVER,0,0,NEVER,0,0]);
 const d=Math.max(int(day,NEVER,DMAX)??0,last);
 n=Math.min(CAP,n+1);
 if(!first)w=Math.min(CAP,w+1);
 if(first){const top=o.mode==='r'?IV.length-1:CHOICE_MAX;if((d>lo||box<1)&&box<top)box=box+1;if(d>lo){okd=Math.min(CAP,okd+1);lo=d}}
 else if(!ok)box=Math.max(0,box-DROP);
 due=ok?d+IV[box]:d;
 const e=[box,d,due-d,okd,lo===NEVER?NEVER:d-lo,n,w];
 h.i[key]=e;
 if(typeof o.tag==='string'&&TAGRE.test(o.tag)&&!ok){if(!h.mx||typeof h.mx!=='object'||Array.isArray(h.mx))h.mx={};const t=cleanMx(own(h.mx,o.tag)?h.mx[o.tag]:null)||[0,NEVER];h.mx[o.tag]=[Math.min(CAP,t[0]+1),Math.max(t[1],d)]}
 return e}
/* stored entry -> the days themselves: [box, last, due, okDays, lastOk, n, wrong] */
const abs=e=>[e[B],e[L],e[L]+e[DI],e[OK],e[OA]<0?NEVER:e[L]-e[OA],e[N],e[W]];
export const hget=(h,key)=>valid(h)&&own(obj(h.i),key)?clean(h.i[key]):null;
export const item=(h,key)=>{const e=hget(h,key);return e&&abs(e)};
export const isDue=(h,key,day=dayNo())=>{const e=hget(h,key);return!!e&&e[L]+e[DI]<=day};
export const isMastered=(h,key)=>{const e=hget(h,key);return!!e&&e[B]>=MASTER_BOX&&e[OK]>=MASTER_DAYS};
/* the keys due on `day` whose key starts with one of `prefixes`, the most fragile first (lowest box, then the longest
   due), at most n */
export function dueList(h,prefixes,n=REVIEW_MAX,day=dayNo()){
 if(!valid(h))return[];const p=Array.isArray(prefixes)?prefixes:[prefixes],out=[];
 for(const k in obj(h.i)){if(!p.some(x=>k.startsWith(x)))continue;const e=clean(h.i[k]);if(e&&e[L]+e[DI]<=day)out.push([k,e[B],e[L]+e[DI]])}
 out.sort((a,b)=>a[1]-b[1]||a[2]-b[2]||(a[0]<b[0]?-1:1));
 return out.slice(0,Math.max(0,n)).map(x=>x[0])}
/* the daily review's questions (docs/features/review.md): the items of `allow` (a Set of keys) that are due, the most
   fragile first; then the weak ones (box 0 or 1, not due yet); then `newN` of `fresh` (keys never answered, in the
   caller's order). At most n; fewer than 3 in all: none (no session today). Mixed: never 3 of one kind (w:, x:, m:) in a
   row when another kind is left. */
export function pickReview(h,allow,fresh=[],day=dayNo(),n=REVIEW_MAX,newN=1){
 const i=valid(h)?obj(h.i):{},due=[],weak=[];
 for(const k in i){if(!allow.has(k))continue;const e=clean(i[k]);if(!e)continue;const d=e[L]+e[DI];
  if(d<=day)due.push([k,e[B],d]);else if(e[B]<=1)weak.push([k,e[B],d])}
 const by=(a,b)=>a[1]-b[1]||a[2]-b[2]||(a[0]<b[0]?-1:1);
 const nw=fresh.filter(k=>okKey(k)&&!own(i,k)).slice(0,newN);
 const pick=[...due.sort(by),...weak.sort(by)].map(x=>x[0]).slice(0,Math.max(0,n-nw.length)).concat(nw).slice(0,n);
 if(pick.length<3)return[];
 const q={};for(const k of pick)(q[k.slice(0,2)]=q[k.slice(0,2)]||[]).push(k);
 const out=[];while(out.length<pick.length){const two=out.length>1&&out.at(-1).slice(0,2)===out.at(-2).slice(0,2)?out.at(-1).slice(0,2):'';
  const ks=Object.keys(q).filter(t=>q[t].length).sort((a,b)=>q[b].length-q[a].length||(a<b?-1:1));
  const t=ks.find(t=>t!==two)||ks[0];out.push(q[t].shift())}
 return out}
/* mastered items; mastered7: those of them answered right in the last 7 days; due: items due today */
export function summary(h,day=dayNo()){
 const r={mastered:0,mastered7:0,due:0};if(!valid(h))return r;
 for(const k in obj(h.i)){const e=clean(h.i[k]);if(!e)continue;if(e[L]+e[DI]<=day)r.due++;if(e[B]>=MASTER_BOX&&e[OK]>=MASTER_DAYS){r.mastered++;if(e[OA]>=0&&e[L]-e[OA]>day-7)r.mastered7++}}
 return r}

/* ---------- joining two devices ---------- */
/* the history of both: every item of either, the larger entry of each (the order above); mistake tags field by field.
   A side that is missing or cannot be read counts as nothing, so an old device's record without h never erases it.
   A side in a newer format wins as it is (this file cannot read it). Returns a new object; neither side is changed. */
export function mergeHist(a,b){
 const va=valid(a),vb=valid(b);
 if(newer(a)||newer(b)){if(!newer(b))return a;if(!newer(a))return b;return +a.v!==+b.v?(+a.v>+b.v?a:b):(JSON.stringify(a)>=JSON.stringify(b)?a:b)}
 if(!va&&!vb)return null;
 const i={},mx={};
 for(const s of[va?a:null,vb?b:null]){if(!s)continue;
  for(const k in obj(s.i)){if(!okKey(k))continue;const e=clean(s.i[k]);if(e)i[k]=later(own(i,k)?i[k]:null,e)}
  for(const t in obj(s.mx)){if(!TAGRE.test(t))continue;const e=cleanMx(s.mx[t]);if(e)mx[t]=own(mx,t)?[Math.max(mx[t][0],e[0]),Math.max(mx[t][1],e[1])]:e}}
 return{v:V,i:sorted(i),mx:sorted(mx)}}

/* ---------- size ---------- */
/* what is saved: every w: and m: item (at most KEEP_WM, the most recent), the KEEP_X most recently answered of the
   rest, mistake tags seen in the last MX_DAYS days. Returns a new, cleaned object with its keys in order. */
export function pruneHist(h,day=dayNo()){
 if(!valid(h))return null;if(newer(h))return h;
 const all=mergeHist(h,null),rec=(a,b)=>all.i[b][L]-all.i[a][L]||(a<b?-1:1);
 const ks=Object.keys(all.i),keep=[...ks.filter(wm).sort(rec).slice(0,KEEP_WM),...ks.filter(k=>!wm(k)).sort(rec).slice(0,KEEP_X)];
 const i={},mx={};for(const k of keep.sort())i[k]=all.i[k];
 for(const t in all.mx)if(all.mx[t][1]>=day-MX_DAYS)mx[t]=all.mx[t];
 return{v:V,i,mx}}

/* what fits in max characters (js/state.js keeps the whole saved record under 28,000; the Sheet refuses 30,000): the
   pruned history, then without its oldest exam items, then without mistake tags; null when even words and skills alone
   do not fit (the record is then saved without a history, as an old device would; this device keeps its own).
   Review of #194, S1: a record full of typed mock-exam answers can be near the Sheet's limit without any history. */
export function fitHist(h,max,day=dayNo()){
 const p=pruneHist(h,day),size=()=>JSON.stringify(p).length;
 if(!p)return null;if(newer(p))return size()<=max?p:null;
 if(size()<=max)return p;
 const xs=Object.keys(p.i).filter(k=>!wm(k)).sort((a,b)=>p.i[a][L]-p.i[b][L]||(a<b?1:-1));   // the oldest first
 while(xs.length&&size()>max)for(const k of xs.splice(0,10))delete p.i[k];
 if(size()>max)p.mx={};
 return size()<=max?p:null}

/* ---------- the first time, from what the record already has ---------- */
const spread=k=>{let x=2166136261;for(let j=0;j<k.length;j++)x=Math.imul(x^k.charCodeAt(j),16777619)>>>0;return x%SPREAD};
/* Once, on a record with no history (or one it cannot read): a word answered before (S.st) starts at its knowledge
   (S.w) but never above box 2, since separate days cannot be proven. The day(s) it was answered right are unknown,
   maybe today, so they do not count: okDays 0, no last right day (review of #194, S5); mastered still needs right
   answers on two real days. Its last day is 0
   (a guess, so any real answer from another device wins the merge over it); its first review is spread over SPREAD
   days. A Beach Run miss (S.r.miss) starts at box 0, due today. Nothing else is read; the old fields are never changed.
   Returns true when it made a history (S.h), false when S already had one (idempotent). */
export function migrateHist(S,day=dayNo()){
 if(!S||typeof S!=='object')return false;
 if(valid(S.h)&&+S.h.v>=V)return false;
 const h=blankHist(),st=obj(S.st),w=obj(S.w);
 for(const en in st){const t=st[en],key='w:'+en;if(!Array.isArray(t)||!(+t[0]>0)||!okKey(key))continue;
  const box=int(w[en],0,2)??0;
  h.i[key]=[box,0,day+spread(key),0,NEVER,int(t[0],0,CAP)??0,int(t[1],0,CAP)??0]}   // last 0: due on day+spread
 for(const k of S.r&&Array.isArray(S.r.miss)?S.r.miss:[]){const key='x:'+k;if(typeof k!=='string'||!okKey(key))continue;
  const e=h.i[key];h.i[key]=e?[0,e[L],day-e[L],e[OK],e[OA],e[N],e[W]]:[0,0,day,0,NEVER,1,1]}
 S.h=valid(S.h)?mergeHist(S.h,h):mergeHist(h,null);   // a broken or older one: what can be read of it is kept
 return true}
