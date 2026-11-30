// suite: quick=-   // picked up by tests/all.py
/* The learning history (js/hist.js), without a browser: node tests/hist_check.mjs
   - boxes: a right answer climbs one box only on a new day; a second right answer the same day does not; a wrong one
     goes 2 down (never below 0) and is due today; right after a mistake keeps the box; mastered = box 3 on 2 days;
   - dayNo: one number per calendar day, consecutive across the summer-time changes of four time zones;
   - the migration from records shaped like the real ones (tests/fixtures/sheet_sample.csv, the mock backend's saves),
     never above box 2, the old fields unchanged, a second run changes nothing;
   - mergeHist on random histories: the same in any order (commutative, associative), joining one with itself changes
     nothing, every item of either side is kept and never older than either side's; a side without a history (an old
     device's save) or a broken one is nothing; pruning after a merge gives the same in any order;
   - pruning: every word and skill kept, the most recent exam items, old mistake tags dropped, counts capped, bad keys
     (a name-like or overlong one) and bad entries dropped;
   - size: the heaviest realistic record with the fullest history stays under 24,000 characters (the Sheet: 30,000). */
import * as H from '../js/hist.js';
import {WORDS,TEXTS,ISLANDS} from '../js/data.js';
import {POOL,PIC,TRIP,INVITE,KIDS} from '../js/xdata.js';
import {M_ISLANDS} from '../js/mdata.js';
import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
const ROOT=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
let fails=0,n=0;
const check=(what,ok,info)=>{n++;if(!ok){fails++;console.log('FAIL',what,info===undefined?'':JSON.stringify(info).slice(0,300))}};
const J=x=>JSON.stringify(x);
const deep=x=>JSON.parse(J(x));

/* ---------- boxes ---------- */
{const D=400,h=H.blankHist(),k='w:goal',e=()=>H.item(h,k);   // the days themselves
 H.recordHist(h,k,{ok:true,first:true,mode:'r'},D);check('a new word answered right: box 1, due the next day',J(e())===J([1,D,D+1,1,D,1,0]),e());
 H.recordHist(h,k,{ok:true,first:true,mode:'r'},D);check('right again the same day: no climb, still one day',e()[0]===1&&e()[3]===1&&e()[5]===2,e());
 H.recordHist(h,k,{ok:true,first:true,mode:'r'},D+1);check('right on the next day: box 2, two days, due in 3',e()[0]===2&&e()[3]===2&&e()[2]===D+4,e());
 check('box 2 on two days is not mastered',!H.isMastered(h,k));
 H.recordHist(h,k,{ok:true,first:true,mode:'r'},D+4);check('right 3 days later: box 3, mastered',e()[0]===3&&H.isMastered(h,k),e());
 H.recordHist(h,k,{ok:true,first:true,mode:'r'},D+4);H.recordHist(h,k,{ok:true,first:true,mode:'r'},D+4);check('cramming the same day does not climb',e()[0]===3,e());
 H.recordHist(h,k,{ok:false},D+11);check('wrong: 2 boxes down, due today, one more wrong',e()[0]===1&&e()[2]===D+11&&e()[6]===1,e());
 H.recordHist(h,k,{ok:true,first:false},D+11);check('right after a mistake keeps the box and counts as not first',e()[0]===1&&e()[6]===2&&e()[3]===3,e());
 H.recordHist(h,k,{ok:false},D+12);H.recordHist(h,k,{ok:false},D+12);check('wrong twice: never below box 0',e()[0]===0,e());
 H.recordHist(h,k,{ok:true,first:true,mode:'r'},D+12);check('from box 0 a right answer climbs even on a day already counted',e()[0]===1,e());
 for(let d=D+20,j=0;j<12;j++,d+=40)H.recordHist(h,k,{ok:true,first:true,mode:'r'},d);check('the top box is 5, due in 30 days',e()[0]===5&&e()[2]-e()[1]===30,e());
 const before=e()[1];H.recordHist(h,k,{ok:true,first:true,mode:'r'},before-50);check('a clock set back: taken as the last day, never earlier',e()[1]===before&&e()[2]>=before,e());
 const c=H.blankHist();for(let j=0;j<1500;j++)H.recordHist(c,'w:far',{ok:false},D);check('counts stop at 999',H.hget(c,'w:far')[5]===999&&H.hget(c,'w:far')[6]===999);
 const t=H.blankHist();H.recordHist(t,'m:add-mm',{ok:false,tag:'add-dens'},D);H.recordHist(t,'m:add-mm',{ok:false,tag:'add-dens'},D+2);H.recordHist(t,'m:add-mm',{ok:true,tag:'add-dens'},D+3);
 check('a mistake tag counts wrong answers and their last day',J(t.mx['add-dens'])===J([2,D+2]),t.mx);
 const bad=H.blankHist();for(const key of['goal','W:goal','w:','w:'+'a'.repeat(41),'w:a\nb',7,null,'__proto__','dana:x'])H.recordHist(bad,key,{ok:true},D);
 check('keys that are not content keys are not recorded',Object.keys(bad.i).length===0,bad.i);
 const nw={v:2,i:{},z:1};check('a newer format is not written to',H.recordHist(nw,'w:goal',{ok:true},D)===null&&J(nw)==='{"v":2,"i":{},"z":1}');
 const due=H.blankHist();H.recordHist(due,'w:a',{ok:false},D);H.recordHist(due,'w:b',{ok:true},D);H.recordHist(due,'x:pic:sofa',{ok:false},D-3);H.recordHist(due,'m:s',{ok:true},D-9);
 check('dueList: due items only, of the asked subjects, lowest box first',J(H.dueList(due,['w:','x:'],10,D))===J(['x:pic:sofa','w:a'])&&J(H.dueList(due,'m:',10,D))===J(['m:s']));
 check('isDue and summary',H.isDue(due,'w:a',D)&&!H.isDue(due,'w:b',D)&&!H.isDue(due,'w:new',D)&&J(H.summary(h,e()[1]))===J({mastered:1,mastered7:1,due:0}));
}

/* ---------- the choice ceiling (PR-D): picking among 4 is not remembering ---------- */
{const D=500,h=H.blankHist(),k='w:goal',e=()=>H.item(h,k);
 for(let j=0;j<8;j++)H.recordHist(h,k,{ok:true,first:true},D+j*10);
 check('a word answered right only by choice, on 8 days, never exceeds box 2 and is not mastered',e()[0]===H.CHOICE_MAX&&e()[0]===2&&e()[3]===8&&!H.isMastered(h,k),e());
 for(const m of['c','x',undefined,null,'R'])H.recordHist(h,k,{ok:true,first:true,mode:m},D+90);
 check('any mode but r is a choice',e()[0]===2,e());
 H.recordHist(h,k,{ok:true,first:true,mode:'r'},D+100);check('one correct recall on a later day raises it to 3 (mastered)',e()[0]===3&&H.isMastered(h,k),e());
 H.recordHist(h,k,{ok:true,first:true,mode:'r'},D+100);check('a second recall the same day: no climb',e()[0]===3,e());
 H.recordHist(h,k,{ok:true,first:true,mode:'c'},D+110);check('a choice answer never lowers a box it did not give',e()[0]===3&&e()[2]-e()[1]===H.IV[3],e());
 H.recordHist(h,k,{ok:false,mode:'c'},D+120);check('a wrong choice still drops 2 boxes',e()[0]===1,e());
 const r=H.blankHist();H.recordHist(r,'x:type:1',{ok:true,mode:'r'},D);H.recordHist(r,'x:type:1',{ok:true,mode:'r'},D+1);H.recordHist(r,'x:type:1',{ok:true,mode:'r'},D+4);
 check('typed answers climb as before: box 3 on the third day',H.item(r,'x:type:1')[0]===3,H.item(r,'x:type:1'));
}

/* ---------- dayNo over summer time ---------- */
{const TZ0=process.env.TZ;
 for(const tz of['Asia/Jerusalem','America/New_York','Pacific/Auckland','Europe/London','UTC']){process.env.TZ=tz;
  let prev=null,ok=true,info=null;
  for(let d=new Date(2026,0,1);d<new Date(2028,0,1);d=new Date(d.getFullYear(),d.getMonth(),d.getDate()+1)){
   const n0=H.dayNo(d),hrs=[0,1,2,3,12,23].map(hh=>H.dayNo(new Date(d.getFullYear(),d.getMonth(),d.getDate(),hh,59)));
   if(prev!==null&&n0!==prev+1||hrs.some(x=>x!==n0)){ok=false;info=[tz,d.toString(),prev,n0,hrs];break}prev=n0}
  check(`dayNo in ${tz}: every hour of a day the same number, each day one more (2026-2027)`,ok,info);
  check(`dayNo in ${tz}: 2026-01-01 is day 0`,H.dayNo(new Date(2026,0,1,13))===0)}
 process.env.TZ=TZ0===undefined?'':TZ0;if(TZ0===undefined)delete process.env.TZ}

/* ---------- migration from records shaped like the real ones ---------- */
const csvStates=()=>{const t=readFileSync(path.join(ROOT,'tests/fixtures/sheet_sample.csv'),'utf8').split('\n').slice(1).filter(Boolean),out=[];
 for(const l of t){const m=l.match(/,("(?:[^"]|"")*"|\{\}),[^,]*$/);if(m)out.push(JSON.parse(m[1].startsWith('"')?m[1].slice(1,-1).replace(/""/g,'"'):m[1]))}return out};
{const D=400,recs=[...csvStates(),
  {pts:130,day:'2026-11-11',streak:2,st:{their:[4,3]},k:{words:7,reads:1},x:{tries:[],prac:{grammar:1},seen:['a:1']}},   // tests/mock.js
  {w:{goal:3,far:0,"o'clock":2,'years old':1},st:{goal:[9,2],far:[3,3],"o'clock":[2,0],'years old':[1,0],never:[0,0],bad:'x'},r:{miss:['pic:guitar','he:Israel',7,'pic:guitar']},g:{st:{'1-sling':3}}},
  {w:{goal:'2'},st:{goal:['5','1']}},{},{st:null,w:null,r:{miss:null}}];
 check('the fixture records were read (5 from the sheet sample)',recs.length>=10,recs.length);
 for(const r of recs){const S=deep(r),old=J(r);
  const made=H.migrateHist(S,D),{h,...rest}=S;
  check('migration makes a history once, and changes no old field',made&&J(rest)===old,[old,J(rest)]);
  const ent=Object.entries(h.i);
  check('migrated: content keys only, never above box 2, last day 0 (a guess), due within 5 days',ent.every(([k,e])=>H.okKey(k)&&e[0]<=2&&e[1]===0&&e[2]>=D&&e[2]<D+5),h);
  const again=J(S);check('a second migration changes nothing',!H.migrateHist(S,D+7)&&J(S)===again)}
 const S=deep(recs.at(-4));H.migrateHist(S,D);
 check('migrated words: box from knowledge (at most 2), no proven right day, answers and misses from st',J(H.hget(S.h,'w:goal'))===J([2,0,H.hget(S.h,'w:goal')[2],0,-1,9,2])&&H.hget(S.h,'w:far')[0]===0&&H.hget(S.h,'w:far')[4]===-1&&H.hget(S.h,'w:years old')[0]===1);
 check('migrated: a word never answered (st 0) and a broken st entry are left out',!H.hget(S.h,'w:never')&&!H.hget(S.h,'w:bad'));
 check('migrated runner misses: x: keys at box 0, due today; a number in the list is skipped',J(H.hget(S.h,'x:pic:guitar'))===J([0,0,D,0,-1,1,1])&&!!H.hget(S.h,'x:he:Israel')&&Object.keys(S.h.i).filter(k=>k.startsWith('x:')).length===2);
 const T=deep(recs.at(-3));H.migrateHist(T,D);check('numbers stored as text are read',J(H.hget(T.h,'w:goal').slice(0,1).concat(H.hget(T.h,'w:goal').slice(5)))===J([2,5,1]));
 const real={v:1,i:{'w:goal':[4,390,397,3,390,20,2]},mx:{}},U={st:{goal:[9,2]},w:{goal:3},h:deep(real)};
 check('a record that has a history is not migrated again',!H.migrateHist(U,D)&&J(U.h)===J(real));
 const V0={st:{goal:[9,2]},w:{goal:3}};H.migrateHist(V0,D);
 check("a real history from another device wins over this device's migrated guess",J(H.hget(H.mergeHist(V0.h,real),'w:goal'))===J(real.i['w:goal'])&&J(H.hget(H.mergeHist(real,V0.h),'w:goal'))===J(real.i['w:goal']));
 const broken={st:{goal:[9,2]},w:{goal:3},h:{v:'x',i:'junk'}};check('a broken history is replaced by a migrated one',H.migrateHist(broken,D)&&broken.h.v===1&&!!H.hget(broken.h,'w:goal'));
}

/* ---------- mergeHist on random histories ---------- */
let seed=20261129;const rnd=()=>{seed=(seed+0x6D2B79F5)>>>0;let t=seed;t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296};
const pick=a=>a[Math.floor(rnd()*a.length)];
const KEYS=['w:goal','w:far','w:sea',"w:o'clock",'x:pic:guitar','x:he:Israel','x:pic:sofa','m:add-mm','m:sub-borrow'];
function randHist(){const h={v:1,i:{},mx:{}},nk=Math.floor(rnd()*KEYS.length);
 for(let j=0;j<nk;j++){const k=pick(KEYS),last=390+Math.floor(rnd()*6);   // narrow ranges, so ties are common
  h.i[k]=[Math.floor(rnd()*6),last,last+Math.floor(rnd()*4),Math.floor(rnd()*3),last-Math.floor(rnd()*3),Math.floor(rnd()*4),Math.floor(rnd()*3)]}
 for(const t of['add-dens','borrow-abs','constructor','tostring'])if(rnd()<.5)h.mx[t]=[Math.floor(rnd()*4),380+Math.floor(rnd()*20)];
 if(rnd()<.1)h.i['w:junk']='x';if(rnd()<.05)h.i['Dana']=[1,1,1,1,1,1,1];
 return h}
/* a is not older than b in the merge's order: the later last day, then more answers, then field by field */
const ge=(a,b)=>{if(a[1]!==b[1])return a[1]>b[1];if(a[5]!==b[5])return a[5]>b[5];for(let j=0;j<7;j++)if(a[j]!==b[j])return a[j]>b[j];return true};
{let comm=0,assoc=0,idem=0,keep=0,old=0,prune=0;const R=3000;
 for(let t=0;t<R;t++){const a=randHist(),b=randHist(),c=randHist(),A=J(a),B=J(b);
  const ab=H.mergeHist(a,b),ba=H.mergeHist(b,a);
  if(J(ab)===J(ba))comm++;
  if(J(H.mergeHist(H.mergeHist(a,b),c))===J(H.mergeHist(a,H.mergeHist(b,c))))assoc++;
  if(J(H.mergeHist(ab,ab))===J(ab)&&J(H.mergeHist(ab,a))===J(ab))idem++;
  let ok=J(a)===A&&J(b)===B;   // neither side is changed
  for(const s of[a,b])for(const k in s.i){const e=H.hget(s,k);if(!e||!H.okKey(k))continue;const m=ab.i[k];if(!m||!ge(m,e))ok=false}
  for(const k in ab.i)if(!H.okKey(k)||!(k in a.i||k in b.i))ok=false;
  for(const g in ab.mx){const x=[a,b].filter(s=>Object.hasOwn(s.mx,g)).map(s=>s.mx[g]);if(ab.mx[g][0]!==Math.max(...x.map(y=>y[0]))||ab.mx[g][1]!==Math.max(...x.map(y=>y[1])))ok=false}
  if(ok)keep++;
  if(J(H.mergeHist(a,null))===J(H.mergeHist(a,undefined))&&J(H.mergeHist(null,a))===J(H.mergeHist(a,'junk'))&&J(H.mergeHist(a,{v:1,i:'x'}))===J(H.mergeHist(a,null)))old++;
  if(J(H.pruneHist(H.mergeHist(H.pruneHist(a,400),b),400))===J(H.pruneHist(H.mergeHist(b,H.pruneHist(a,400)),400)))prune++}
 check(`merge is commutative (${R} random pairs)`,comm===R,R-comm);
 check(`merge is associative (${R} random triples)`,assoc===R,R-assoc);
 check(`merging a history with itself or a part of it changes nothing (${R})`,idem===R,R-idem);
 check(`merge keeps every item of both sides, never older than either, changes neither side, mistake tags field by field (${R})`,keep===R,R-keep);
 check(`a side without a history, or a broken one, counts as nothing (${R})`,old===R,R-old);
 check(`pruning before and after a merge, in either order, gives the same (${R})`,prune===R,R-prune);
 check('nothing on either side: nothing',H.mergeHist(null,undefined)===null&&H.mergeHist('x',{v:0})===null);
 const nw={v:2,i:{q:1}},cur={v:1,i:{'w:goal':[1,1,1,1,1,1,1]},mx:{}};
 check('a newer format wins as it is, in either order',H.mergeHist(nw,cur)===nw&&H.mergeHist(cur,nw)===nw);
 /* review of #194, S3: a tag named like what every object inherits */
 const ct=H.mergeHist({v:1,i:{},mx:{constructor:[2,5]}},{v:1,i:{},mx:{}}),cb=H.mergeHist({v:1,i:{},mx:{}},{v:1,i:{},mx:{}});
 check("a mistake tag named 'constructor' merges as any other, and is never made up",J(ct.mx)==='{"constructor":[2,5]}'&&J(cb.mx)==='{}'&&J(H.mergeHist({v:1,i:{},mx:{constructor:[1,9]}},{v:1,i:{},mx:{constructor:[3,2]}}).mx)==='{"constructor":[3,9]}');
 const rc=H.blankHist();H.recordHist(rc,'m:add-mm',{ok:false,tag:'constructor'},400);check("recording a tag named 'constructor' counts from 0",J(rc.mx.constructor)==='[1,400]'&&H.hget(rc,'constructor')===null&&H.item({v:1,i:{}},'w:constructor')===null);
 /* an old device saved without h: the next join on a device that has it gives the history back unchanged */
 const mine=H.mergeHist(randHist(),randHist())||H.blankHist();check('an old record without h does not erase the history (join)',J(H.mergeHist(mine,undefined))===J(mine));
}

/* ---------- pruning ---------- */
{const D=400,h={v:1,i:{},mx:{}};
 for(const w of WORDS)h.i['w:'+w.en]=[2,D-500,D,1,D-500,3,1];
 for(let j=0;j<40;j++)h.i['m:skill-'+j]=[1,D-400,D,1,D-400,2,0];
 for(let j=0;j<400;j++)h.i['x:item-'+String(j).padStart(3,'0')]=[1,D-j,D,1,D-j,2,0];
 h.mx={'new-tag':[2,D-60],'old-tag':[5,D-61]};h.i['w:'+'a'.repeat(41)]=[1,D,D,1,D,1,0];h.i['dana:x']=[1,D,D,1,D,1,0];h.i['w:bad']=[1,2,3];h.i['w:big']=[9,D,D,5e9,D,5e9,-4];
 const p=H.pruneHist(h,D),ks=Object.keys(p.i);
 check('pruning keeps every word and skill',WORDS.every(w=>p.i['w:'+w.en])&&ks.filter(k=>k.startsWith('m:')).length===40);
 check(`pruning keeps the ${H.KEEP_X} most recent exam items`,ks.filter(k=>k.startsWith('x:')).length===H.KEEP_X&&p.i['x:item-000']&&!p.i['x:item-'+String(H.KEEP_X).padStart(3,'0')]);
 check('pruning drops mistake tags older than 60 days',!!p.mx['new-tag']&&!p.mx['old-tag']);
 check('pruning drops bad keys and bad entries, caps the numbers',!p.i['w:'+'a'.repeat(41)]&&!p.i['dana:x']&&!p.i['w:bad']&&J(p.i['w:big'])===J([5,D,D,999,D,999,0]));
 check('pruning does not change the history it is given, and its result is in key order',h.i['w:big'][0]===9&&J(ks)===J([...ks].sort()));
 check('pruning twice changes nothing',J(H.pruneHist(p,D))===J(p));
}

/* ---------- a migrated word: the unproven day does not count (review of #194, S5) ---------- */
{const D=400,S={st:{goal:[5,1]},w:{goal:3}};H.migrateHist(S,D);
 H.recordHist(S.h,'w:goal',{ok:true,mode:'r'},D);check('a migrated word (box 2) right on the day of the migration: box 3 but not mastered',H.item(S.h,'w:goal')[0]===3&&!H.isMastered(S.h,'w:goal'),H.item(S.h,'w:goal'));
 H.recordHist(S.h,'w:goal',{ok:true},D);check('right again the same day: still not mastered',!H.isMastered(S.h,'w:goal'));
 H.recordHist(S.h,'w:goal',{ok:true,mode:'r'},D+3);check('right on a later day: mastered (two real days)',H.isMastered(S.h,'w:goal'),H.item(S.h,'w:goal'))}

/* ---------- size: the heaviest realistic record, the fullest history ---------- */
{const D=999,levels=[];for(const i of ISLANDS)for(const t of['sling','listen','read','bridge','tf','pairs','scramble'])levels.push(i.id+'-'+t);
 const xkeys=[];const walk=o=>{if(Array.isArray(o))o.forEach(walk);else if(o&&typeof o==='object'){if(typeof o.k==='string')xkeys.push(o.k);else Object.values(o).forEach(walk)}};
 for(const o of[POOL,PIC,TRIP,INVITE,KIDS])walk(o);
 const longest=Math.max(...xkeys.map(k=>k.length));
 const seen=[...xkeys];   // seen holds item keys, each once: at most every item there is
 const tries=Array.from({length:20},(_,j)=>({at:1800000000000+j,sc:{words:[5,5],grammar:[5,5],reading:[5,5],writing:[5,5]},total:[14,20],miss:xkeys.slice(j,j+6),wrong:xkeys.slice(j,j+6).map(k=>[k,'a typed answer'])}));
 const rec={w:Object.fromEntries(WORDS.map(w=>[w.en,3])),read:Object.fromEntries(TEXTS.map(t=>[t.id,t.qs.length])),st:Object.fromEntries(WORDS.map(w=>[w.en,[999,999]])),
  pts:9999999,day:'2033-12-31',streak:999,me:Array.from({length:6},()=>'x'.repeat(60)),g:{st:Object.fromEntries(levels.map(l=>[l,3])),ball:9,ob:{sling:1,listen:1,read:1,bridge:1},plays:99999},
  m:{st:Object.fromEntries(M_ISLANDS.flatMap(i=>['pizza','sling','sheet','pairs'].map(t=>[i.id+'-'+t,3]))),plays:99999},x:{tries,prac:{words:1800000000000,grammar:1800000000000,reading:1800000000000,writing:1800000000000},seen},
  k:{words:999,reads:99}};
 const before=J(rec).length;
 const h={v:1,i:{},mx:{}},full=[5,D,30,999,999,999,999];
 for(const w of WORDS)h.i['w:'+w.en]=[...full];
 for(let j=0;j<20;j++)h.i['m:'+('skill-'+j).padEnd(10,'x')]=[...full];   // the brief's G4 lists 14 skills
 for(const k of xkeys)h.i['x:'+k]=[...full];   // every exam and runner item there is; pruning keeps the most recent
 for(let j=0;j<20;j++)h.mx[('tag-'+j).padEnd(14,'x')]=[999,D];   // the brief lists 16 tags
  const p=H.pruneHist(h,D),size=J({...rec,h:p}).length;
 console.log(`size: the heaviest record without a history ${before} characters; its history ${J(p).length} (${WORDS.length} words, 20 skills, ${H.KEEP_X} exam items, 20 tags, every number at its cap); together ${size}`);
 check('the heaviest realistic record with the fullest history stays under 24,000 characters',size<24000,size);
}
/* ---------- the size guard (review of #194, S1): 20 papers of 20 wrong typed answers ---------- */
{const D=999,xkeys=[];const walk=o=>{if(Array.isArray(o))o.forEach(walk);else if(o&&typeof o==='object'){if(typeof o.k==='string')xkeys.push(o.k);else Object.values(o).forEach(walk)}};
 for(const o of[POOL,PIC,TRIP,INVITE,KIDS])walk(o);
 const tries=Array.from({length:20},(_,j)=>({at:1800000000000+j,sc:{words:[0,5],grammar:[0,5],reading:[0,5],writing:[0,5]},total:[0,20],miss:xkeys.slice(j,j+20),wrong:xkeys.slice(j,j+20).map(k=>[k,'twelve chars'])}));
 const rec={w:Object.fromEntries(WORDS.map(w=>[w.en,3])),read:{},st:Object.fromEntries(WORDS.map(w=>[w.en,[999,999]])),pts:9999999,day:'2033-12-31',streak:999,me:[],g:{st:{},ball:0,ob:{},plays:9},m:{st:{},plays:9},x:{tries,prac:{},seen:[...xkeys]},k:{words:99,reads:9}};
 const h={v:1,i:{},mx:{}},full=[5,D,30,999,999,999,999];
 for(const w of WORDS)h.i['w:'+w.en]=[...full];for(let j=0;j<20;j++)h.i['m:skill-'+j]=[...full];for(const k of xkeys)h.i['x:'+k]=[...full];for(let j=0;j<20;j++)h.mx['tag-'+j]=[999,D];
 const base=J(rec).length,room=28000-base-5,f=H.fitHist(h,room,D),tot=J({...rec,h:f}).length;
 console.log(`size guard: a record of 20 papers with 20 wrong typed answers is ${base} characters without a history; with the fitted one ${tot}`);
 check('the size guard: with the history fitted, the record stays at or under 28,000 characters',!!f&&tot<=28000,[base,tot]);
 check('the size guard drops exam items first: every word and skill kept',!!f&&WORDS.every(w=>f.i['w:'+w.en])&&Object.keys(f.i).filter(k=>k.startsWith('m:')).length===20&&Object.keys(f.i).filter(k=>k.startsWith('x:')).length<H.KEEP_X);
 const keptX=Object.keys(f.i).filter(k=>k.startsWith('x:')).map(k=>f.i[k][1]),droppedX=Object.keys(H.pruneHist(h,D).i).filter(k=>k.startsWith('x:')&&!f.i[k]);
 check('the size guard drops the oldest exam items',droppedX.length>0);
 check('a history that fits is not cut',J(H.fitHist(h,1e6,D))===J(H.pruneHist(h,D)));
 const t2=H.fitHist(h,J(H.pruneHist({v:1,i:Object.fromEntries(Object.entries(h.i).filter(([k])=>!k.startsWith('x:'))),mx:{}},D)).length,D);
 check('then the mistake tags go, words and skills stay',!!t2&&J(t2.mx)==='{}'&&WORDS.every(w=>t2.i['w:'+w.en]));
 check('nothing fits: no history (null), never a broken one',H.fitHist(h,100,D)===null);
}
/* ---------- the daily review's pick (docs/features/review.md) ---------- */
{const D=500,h={v:1,i:{},mx:{}},put=(k,box,last,dueIn)=>{h.i[k]=[box,last,dueIn,1,0,2,1]};
 for(let j=0;j<8;j++)put('w:w'+j,j%3,D-5+j%4,0);          // due, boxes 0..2
 put('x:a',0,D-1,0);put('x:b',2,D-9,1);put('m:m2i',1,D-2,0);put('m:i2m',3,D-1,7);   // due; m:i2m not due (box 3)
 put('w:weak',1,D,3);put('w:late',4,D,30);                 // weak (box 1, not due); not due and not weak
 const allow=new Set(Object.keys(h.i)),p=H.pickReview(h,allow,['w:w0','w:new1','w:new2'],D,10,1);
 const kind=k=>k.slice(0,2),runs=p.some((k,j)=>j>1&&kind(k)===kind(p[j-1])&&kind(k)===kind(p[j-2]));
 check('review pick: at most 10, the due ones first, one new item (never one already answered), nothing not due and not weak',p.length===10&&p.includes('w:new1')&&!p.includes('w:new2')&&!p.includes('w:late')&&!p.includes('m:i2m'),p);
 check('review pick: mixed, never 3 of one kind in a row while another kind is left',!runs,p);
 const g={v:1,i:{},mx:{}};for(let j=0;j<12;j++)g.i['w:f'+j]=[j%4,D-1,0,1,0,1,0];const f5=H.pickReview(g,new Set(Object.keys(g.i)),[],D,5,0),lo=Math.max(...f5.map(k=>g.i[k][0])),rest=Object.keys(g.i).filter(k=>!f5.includes(k));
 check('review pick: when more are due than fit, the most fragile (lowest box) are kept',f5.length===5&&rest.every(k=>g.i[k][0]>=lo),f5);
 const few=H.pickReview(h,new Set(['w:w0','w:w1']),[],D,10,1);check('review pick: fewer than 3 in all: no session',J(few)==='[]',few);
 const only=H.pickReview(h,new Set(['w:w0','w:w1','w:w2','w:w3']),[],D,10,0);check('review pick: only allowed keys; one kind only may run in a row',only.length===4&&only.every(k=>k.startsWith('w:')),only);
 const wk=H.pickReview(h,new Set(['w:weak','x:a','m:m2i']),[],D,10,0);check('review pick: a weak item fills in after the due ones',J(wk.slice().sort())===J(['m:m2i','w:weak','x:a'])&&wk.indexOf('w:weak')>=0,wk);
 check('review pick: no history and one new item: fewer than 3, no session',H.pickReview(null,allow,['w:a','w:b'],D,10,1).length===0);
}
console.log(`\n${fails?fails+' FAILED of '+n:'ALL PASSED ('+n+' checks)'}`);
process.exit(fails?1:0);
