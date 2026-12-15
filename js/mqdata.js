/* Fraction Bay, the quantity island (אי הכמויות, "השבר כחלק מכמות"), behind the device switch ?part=1 (js/mdata.js PART_ON).
   Every exercise here is OURS, not the teacher's: the workbook pages (שבילים פלוס 13, pages 78 to 94) were not available.
   Everything is flagged for her review in docs/TEACHER_REVIEW.md, "Fractions of a quantity".
   Four kinds, whole-number answers only:
   - one: 1/d of N          (q-one)
   - many: n/d of N         (q-many)
   - whole: 1/d (or n/d) of a number is a, find the number   (q-whole)
   - word: short word problems in Hebrew, one or two steps, no names and no brands   (q-word)
   An item: {kind, skill, q (plain text, "3/4 מ־20": mtext() sets the number runs left to right), ask, ans (whole number),
   alts [{v, why, tag}] (known slips, matched against what the pupil typed), steps [plain text, as in mdata.js]}. */

const R=(a,b)=>a+Math.floor(Math.random()*(b-a+1));
const pick=a=>a[Math.floor(Math.random()*a.length)];
const shuf=a=>{a=[...a];for(let i=a.length-1;i>0;i--){const j=Math.random()*(i+1)|0;[a[i],a[j]]=[a[j],a[i]]}return a};
const gcd=(a,b)=>b?gcd(b,a%b):a;
const fx=(n,d)=>n+'/'+d;

/* the known slips of a quantity exercise; a slip that gives the right answer or the same number as another is dropped */
function pack(o,cands){
 const alts=[],seen=new Set([o.ans]);
 for(const [v,why,tag] of cands){if(!Number.isInteger(v)||v<=0||seen.has(v))continue;seen.add(v);alts.push({v,why,tag})}
 return{...o,alts}}

/* 1/d of N */
export function one(d=pick([2,3,4,5,6,8,10]),k=R(3,Math.min(12,Math.floor(100/d)))){
 const N=d*k;
 return pack({kind:'one',skill:'q-one',hint:`כדי לקבל חלק אחד מחלקים ל־${d} חלקים שווים: ${N} ÷ ${d}`,q:`${fx(1,d)} מ־${N}`,ask:`כמה הם ${fx(1,d)} מ־${N}?`,ans:k,N,
  steps:[`מחלקים את ${N} ל־${d} חלקים שווים: ${N} ÷ ${d} = ${k}`,`חלק אחד הוא ${k}, אז ${fx(1,d)} מ־${N} הם ${k}`]},
  [[N-k,`${N-k} הוא מה שנשאר. מבקשים חלק אחד מתוך ${d}: ${N} ÷ ${d}`,'q-rest'],
   [N*d,`לא כופלים במכנה. כדי לקבל חלק אחד מחלקים: ${N} ÷ ${d}`,'q-mult-den'],
   [d,`${d} הוא המכנה, לא התשובה. מחלקים: ${N} ÷ ${d}`,'q-den']])}

/* n/d of N, n at least 2 and not a multiple of a common factor, so the fraction is already in its simplest form */
export function many(d=pick([3,4,5,6,8,10]),n=0,k=0){
 if(!n){const ns=[];for(let x=2;x<d;x++)if(gcd(x,d)===1)ns.push(x);n=pick(ns)}
 if(!k)k=R(3,Math.min(12,Math.floor(120/d)));
 const N=d*k,ans=k*n;
 return pack({kind:'many',skill:'q-many',q:`${fx(n,d)} מ־${N}`,ask:`כמה הם ${fx(n,d)} מ־${N}?`,ans,N,
  steps:[`קודם מוצאים חלק אחד: ${N} ÷ ${d} = ${k}`,`ואז לוקחים ${n} חלקים: ${k} × ${n} = ${ans}`]},
  [[k,`מצאתם חלק אחד בלבד (${k}). צריך ${n} חלקים: ${k} × ${n}`,'q-one-part'],
   [N-ans,`${N-ans} הוא מה שנשאר. מבקשים ${n} חלקים מתוך ${d}: ${k} × ${n}`,'q-rest'],
   [N%n===0?N/n:0,`מחלקים במכנה (${d}), לא במונה (${n})`,'q-div-num'],
   [N*n,`לא כופלים את ${N} ב־${n}. קודם מחלקים ל־${d} חלקים: ${N} ÷ ${d}`,'q-mult-all']])}

/* the number when a part of it is known. unit: 1/d of it is k. several: n/d of it is n*k */
export function whole(d=pick([2,3,4,5,6,8,10]),n=1,k=0){
 if(!k)k=n===1?R(3,Math.min(12,Math.floor(100/d))):R(3,Math.min(10,Math.floor(100/d)));
 const N=d*k,b=n*k;
 if(n===1)return pack({kind:'whole',skill:'q-whole',q:`${fx(1,d)} מהמספר הוא ${b}. מהו המספר?`,ask:'מהו המספר?',ans:N,short:`${fx(1,d)} ממספר = ${b}`,
  steps:[`${b} הוא חלק אחד מתוך ${d} חלקים שווים`,`לכן כל המספר הוא ${b} × ${d} = ${N}`]},
  [[b%d===0?b/d:0,`החלק קטן מהמספר כולו, אז המספר גדול מ־${b}. כופלים ב־${d}`,'q-whole-div'],
   [b,`${b} הוא רק חלק אחד. כל המספר הוא ${d} חלקים כאלה`,'q-part-only'],
   [b+d,`לא מחברים. ${d} חלקים שווים ל־${b} כל אחד: ${b} × ${d}`,'q-whole-add']]);
 return pack({kind:'whole',skill:'q-whole',q:`${fx(n,d)} מהמספר הוא ${b}. מהו המספר?`,ask:'מהו המספר?',ans:N,short:`${fx(n,d)} ממספר = ${b}`,
  steps:[`${n} חלקים הם ${b}, אז חלק אחד הוא ${b} ÷ ${n} = ${k}`,`כל המספר הוא ${d} חלקים: ${k} × ${d} = ${N}`]},
  [[k,`${k} הוא חלק אחד בלבד. כל המספר הוא ${d} חלקים: ${k} × ${d}`,'q-part-only'],
   [b*d,`קודם מוצאים חלק אחד: ${b} ÷ ${n}, ואז כופלים ב־${d}`,'q-whole-mult-all']])}

/* ---------- word problems: generic, no names, no brands, everyday things; a fraction is written 3/4 and set left to right by mtext ---------- */
/* a: the part of a quantity (one step). b: the part and what is left (two steps). c: the whole from a part. */
const A=[
 (f,N)=>[`בספרייה של בית הספר יש ${N} ספרים. ${f} מהם הם ספרי הרפתקאות. כמה ספרי הרפתקאות יש בספרייה?`],
 (f,N)=>[`סרט צבעוני באורך ${N} סנטימטרים. חותכים ממנו ${f}. כמה סנטימטרים חותכים?`],
 (f,N)=>[`בגינה יש ${N} פרחים. ${f} מהפרחים אדומים. כמה פרחים אדומים יש בגינה?`],
 (f,N)=>[`בטיול השנתי השתתפו ${N} ילדים. ${f} מהם הלכו ברגל. כמה ילדים הלכו ברגל?`],
 (f,N)=>[`בחבילה יש ${N} מדבקות. ${f} מהמדבקות הן מדבקות כוכבים. כמה מדבקות כוכבים יש בחבילה?`],
 (f,N)=>[`בקבוק מכיל ${N} מיליליטר מיץ. שותים ${f} מהמיץ. כמה מיליליטר שותים?`]];
const B=[
 (f,N)=>[`במגרש החנייה יש ${N} מכוניות. ${f} מהן לבנות. כמה מכוניות אינן לבנות?`],
 (f,N)=>[`בכיס יש ${N} שקלים. מוציאים ${f} מהסכום על חוברת. כמה שקלים נשארים בכיס?`],
 (f,N)=>[`בכיתה ${N} ילדים. ${f} מהם נעדרים היום. כמה ילדים נמצאים בכיתה?`],
 (f,N)=>[`באגרטל ${N} פרחים. ${f} מהם קמלו. כמה פרחים לא קמלו?`],
 (f,N)=>[`בצלחת יש ${N} עוגיות. אוכלים ${f} מהן. כמה עוגיות נשארות בצלחת?`]];
const C=[
 (f,b)=>[`בשקית יש גולות. ${f} מהגולות הן כחולות, ויש ${b} גולות כחולות. כמה גולות יש בשקית?`],
 (f,b)=>[`${b} תלמידים משתתפים בחוג ציור. הם ${f} מכל תלמידי השכבה. כמה תלמידים יש בשכבה?`],
 (f,b)=>[`עברנו ${b} קילומטרים מהדרך, וזה ${f} מכל הדרך. מה אורך הדרך כולה בקילומטרים?`],
 (f,b)=>[`בקופת החיסכון יש ${b} שקלים. זה ${f} מהסכום שצריך כדי לקנות משחק. כמה שקלים עולה המשחק?`]];

/* the largest amount a story can have (a class of 100 children is not a story a child believes); default 100 */
const CAP_B=[100,100,40,40,40];
const FRAC_A=[[1,2],[1,3],[1,4],[1,5],[1,10],[2,3],[3,4],[2,5],[3,5],[3,10],[7,10]];
/* word problems are about everyday amounts: the whole is at least 20 */
const kmin=d=>Math.max(3,Math.ceil(20/d));
const fracFor=unit=>{const l=FRAC_A.filter(([n])=>unit?n===1:n>1);return pick(l)};

export function word(t=pick(['a','a','b','b','c','c']),i=-1){
 if(t==='a'){const [n,d]=fracFor(Math.random()<.5),k=R(kmin(d),Math.min(12,Math.floor(100/d))),N=d*k,ans=n*k,f=fx(n,d),tpl=A[i<0?R(0,A.length-1):i];
  return pack({kind:'word',skill:'q-word',t,tpl:A.indexOf(tpl),hint:n===1?`חלק אחד: ${N} ÷ ${d}`:'',q:tpl(f,N)[0],short:`בעיה מילולית: ${f} מ־${N}`,ask:'כמה?',ans,
   steps:[`חלק אחד: ${N} ÷ ${d} = ${k}`,...(n>1?[`${n} חלקים: ${k} × ${n} = ${ans}`]:[]),`התשובה: ${ans}`]},
   [[n>1?k:0,`מצאתם חלק אחד (${k}). צריך ${n} חלקים: ${k} × ${n}`,'q-one-part'],[N-ans,`${N-ans} הוא מה שנשאר. השאלה על החלק עצמו`,'q-rest']])}
 if(t==='b'){const ti=i<0?R(0,B.length-1):i,[n,d]=fracFor(Math.random()<.4),k=R(kmin(d),Math.min(12,Math.floor(CAP_B[ti]/d))),N=d*k,part=n*k,ans=N-part,f=fx(n,d),tpl=B[ti];
  return pack({kind:'word',skill:'q-word',t,tpl:B.indexOf(tpl),hint:n===1?`חלק אחד: ${N} ÷ ${d}`:'',q:tpl(f,N)[0],short:`בעיה מילולית: ${f} מ־${N}`,ask:'כמה?',ans,
   steps:[`חלק אחד: ${N} ÷ ${d} = ${k}`,...(n>1?[`${n} חלקים: ${k} × ${n} = ${part}`]:[]),`ממה שנשאר: ${N} − ${part} = ${ans}`]},
   [[part,`${part} הוא החלק של ${f}. השאלה על מה שנשאר: ${N} − ${part}`,'q-stopped-early'],[n>1?k:0,`${k} הוא חלק אחד בלבד. צריך ${n} חלקים, ואז להוריד מ־${N}`,'q-one-part']])}
 const [n,d]=fracFor(Math.random()<.6),k=R(kmin(d),Math.min(10,Math.floor(100/d))),b=n*k,ans=d*k,f=fx(n,d),tpl=C[i<0?R(0,C.length-1):i];
 return pack({kind:'word',skill:'q-word',t:'c',tpl:C.indexOf(tpl),q:tpl(f,b)[0],short:`בעיה מילולית: ${f} ממספר = ${b}`,ask:'כמה?',ans,
  steps:[...(n>1?[`${n} חלקים הם ${b}, אז חלק אחד: ${b} ÷ ${n} = ${k}`]:[`${b} הוא חלק אחד מתוך ${d}`]),`כל הכמות היא ${d} חלקים: ${k} × ${d} = ${ans}`]},
  [[b,`${b} הוא רק החלק. הכמות כולה גדולה יותר`,'q-part-only'],[n>1?k:0,`${k} הוא חלק אחד בלבד. כל הכמות היא ${d} חלקים`,'q-part-only']])}

/* a fresh exercise of the same kind as p (the item "comes back" with new numbers) */
/* n/d of a number is b, n at least 2 and n/d in simplest form (never 2/4 or 3/3) */
const wholeMany=()=>{const d=pick([3,4,5,6,8,10]),ns=[];for(let x=2;x<d;x++)if(gcd(x,d)===1)ns.push(x);return whole(d,pick(ns))};
export function again(p){return p.kind==='one'?one():p.kind==='many'?many():p.kind==='whole'?(p.q.startsWith('1/')?whole():wholeMany()):word(p.t,p.tpl)}

/* a set for a level, no two with the same question */
export function qset(type,n){
 const out=[],seen=new Set();
 const mk={
  qpart:i=>i<3?one():many(),
  qwhole:i=>i<4?whole():wholeMany(),
  qword:i=>i<2?word('a'):i<4?word('b'):word('c')}[type];
 if(!mk)return out;
 for(let k=0;k<n*30&&out.length<n;k++){const p=mk(out.length);if(!seen.has(p.q)){seen.add(p.q);out.push(p)}}
 return out}
export const Q_COUNT={qpart:6,qwhole:6,qword:6};
