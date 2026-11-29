// suite:   // picked up by tests/all.py
// Math content: about 30,000 generated Fraction Bay exercises, each checked for a right answer and a well-formed question.
import * as M from '../js/mdata.js';   // node tests/mdata_check.mjs: 30,000 generated exercises, checked
const {top,same,formOK,F}=M;let bad=0,n=0,tagged=0;
const SKILLS=/^(m2i|i2m|add-(ff|mf|mm)(-c)?|sub-(ff|mf|mm)(-b)?|sub-wm)$/;
const TAGS={m2i:['m2i-no-mult','m2i-sub','den-change','w-off','m2i-mult-n'],i2m:['i2m-too-many-w','i2m-too-few-w','i2m-rem-flip','i2m-swap','i2m-rem-off'],
 add:['add-dens','carry-lost','w-count','n-count'],sub:['borrow-abs','borrow-keep-w','w-count','n-count']};
function skillOf(p){if(p.kind==='m2i'||p.kind==='i2m')return p.kind;const w1=p.a.w,w2=p.b.w;
 if(p.kind==='add')return'add-'+(w1&&w2?'mm':w1?'mf':'ff')+(p.a.n+p.b.n>=p.a.d?'-c':'');
 if(p.a.n===0)return'sub-wm';return'sub-'+(w2?'mm':w1?'mf':'ff')+(p.a.n<p.b.n?'-b':'')}
/* the distractor each tag stands for, worked out again from the exercise */
function slip(p,t){const d=p.ans.d;
 if(p.kind==='m2i'){const {w,n}=p.a;return{'m2i-no-mult':F(0,w+n,d),'m2i-sub':F(0,w*d-n,d),'den-change':F(0,w*d+n,w*d),'w-off':F(0,(w+1)*d+n,d),'m2i-mult-n':F(0,w*n+d,d)}[t]}
 if(p.kind==='i2m'){const {w,n}=p.ans;return{'i2m-too-many-w':F(w+1,n,d),'i2m-too-few-w':F(w-1,n,d),'i2m-rem-flip':F(w,d-n,d),'i2m-swap':F(n,w,d),'i2m-rem-off':F(w,n+1,d)}[t]}
 const w1=p.a.w,a1=p.a.n,w2=p.b.w,b1=p.b.n,c={'w-count':F(p.ans.w+1,p.ans.n,d),'n-count':F(p.ans.w,(p.ans.n+1)%d,d)};
 if(p.kind==='add')return{...c,'add-dens':F(w1+w2,a1+b1,2*d),'carry-lost':F(w1+w2,a1+b1-d,d)}[t];
 return{...c,'borrow-abs':F(Math.max(0,w1-w2),Math.abs(a1-b1),d),'borrow-keep-w':F(Math.max(0,w1-w2),a1+d-b1,d)}[t]}
const chk=(p,label)=>{n++;
 const va=top(p.a)/p.a.d, vb=p.b?top(p.b)/p.b.d:0, v=top(p.ans)/p.ans.d;
 const exp=p.kind==='add'?va+vb:p.kind==='sub'?va-vb:va;
 const err=[];
 if(Math.abs(exp-v)>1e-9)err.push('value');
 if(!formOK(p.ans,p.form))err.push('form');
 if(p.alts.length<3)err.push('alts'+p.alts.length);
 for(const x of p.alts){if(same(x.f,p.ans))err.push('altSame');if(!formOK(x.f,p.form))err.push('altForm')}
 if(p.kind==='sub'&&p.borrow&&!(p.a.n<p.b.n))err.push('noborrow');
 if(p.kind==='add'&&p.carry!==(p.a.n+p.b.n>=p.a.d))err.push('carry');
 if(p.a.n>=p.a.d&&p.kind!=='i2m')err.push('aform');
 // the learning history's keys (docs/LEARNING_BRIEF.md G4): the skill is the one the numbers show, and every tagged
 // distractor is exactly the slip its tag names
 const sk=skillOf(p);if(p.skill!==sk||!SKILLS.test(p.skill||''))err.push('skill '+p.skill+'≠'+sk);
 for(const x of p.alts){if(x.tag===undefined)err.push('noTag');else if(x.tag){const e=slip(p,x.tag);if(!TAGS[p.kind].includes(x.tag))err.push('tagKind '+x.tag);else if(!e||e.w!==x.f.w||e.n!==x.f.n||e.d!==x.f.d)err.push('tag '+x.tag)}}
 tagged+=p.alts.filter(x=>x.tag).length;
 if(err.length){bad++;if(bad<15)console.log(label,err.join(','),JSON.stringify([p.a,p.b,p.ans]))}};
for(let i=0;i<3000;i++){chk(M.m2i(),'m2i');chk(M.i2m(),'i2m');chk(M.add(),'add');chk(M.sub(),'sub');chk(M.sub('ff'),'subff');chk(M.add('ff',false),'addff')}
for(const m of['conv','add','sub'])for(let i=0;i<300;i++){const s=M.pizzaSet(m,4);if(s.length<4){bad++;console.log('pizzaSet short',m,s.length)}s.forEach(p=>{chk(p,'pz'+m);if(M.pizzasFor(p)>4)console.log('big')})}
for(const m of['conv','add','sub','exam'])for(let i=0;i<300;i++){const s=M.set(m,m==='exam'?10:6);if(s.length<(m==='exam'?10:6))console.log('short',m,s.length);s.forEach(p=>chk(p,'set'+m))}
const seenSkills=new Set();for(let i=0;i<3000;i++)for(const p of[M.m2i(),M.i2m(),M.add(),M.sub(),M.sub('ff'),M.add('ff',false),M.add('ff',true)])seenSkills.add(p.skill);
const ALL14=['m2i','i2m','add-ff','add-ff-c','add-mf','add-mf-c','add-mm','add-mm-c','sub-ff','sub-mf','sub-mf-b','sub-mm','sub-mm-b','sub-wm'];
if(ALL14.some(k=>!seenSkills.has(k))){bad++;console.log('skills never made',ALL14.filter(k=>!seenSkills.has(k)))}
console.log('skills and tags: every exercise has its skill, all 14 skills made; '+tagged+' tagged distractors, each exactly its slip');
console.log('checked',n,'bad',bad);if(bad)process.exitCode=1;   // a bad exercise fails the run (tests/all.py reads the exit code)
const ex=[M.m2i(4,2,3),M.i2m(5,2,1),M.add('mm',true,5),M.sub('mm',true,4),M.sub('wm',true,3)];
for(const p of ex)console.log(p.kind,M.fx(p.a),p.op||'',p.b?M.fx(p.b):'','=',M.fx(p.ans),'| alts',p.alts.slice(0,3).map(x=>M.fx(x.f)+' ('+x.why+')').join(' ; '),'| steps',p.steps.join(' / '));
