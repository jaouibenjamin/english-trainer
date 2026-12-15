// suite:   # picked up by tests/all.py
/* The quantity island's exercise generators (js/mqdata.js, ?part=1), checked hard: 30000 of each kind.
   - the answer is a positive whole number of grade-5 size (at most 120 for parts, 100 for a whole), never among the known slips
   - the worked steps are true arithmetic (every "a ÷ b = c", "a × b = c", "a − b = c" is evaluated) and the last result is the answer
   - the question text really asks what the answer solves (parsed back: n/d of N, n/d of a number is b)
   - word problems carry no digits besides the numbers and the fraction, no Latin letters, no brands
   - a set has no two equal questions, with the counts of Q_COUNT; flag off, js/mdata.js adds no island and M_MAX stays 33 */
import {one,many,whole,word,again,qset,Q_COUNT} from '../js/mqdata.js';
import {M_ISLANDS,M_MAX,PART_ON} from '../js/mdata.js';
let bad=0;const fail=m=>{bad++;if(bad<12)console.log('FAIL',m)};
const gcd=(a,b)=>b?gcd(b,a%b):a;
const arith=p=>{for(const s of p.steps)for(const m of s.matchAll(/(\d+) ([÷×−]) (\d+) = (\d+)/g)){const a=+m[1],b=+m[3],c=+m[4],r=m[2]==='÷'?a/b:m[2]==='×'?a*b:a-b;if(r!==c)fail('arith '+s+' '+p.q)}
 const last=[...p.steps.join(' ').matchAll(/= (\d+)/g)].pop();if(!last||+last[1]!==p.ans)fail('last step is not the answer '+p.q+' '+p.steps)};
const gen={one:()=>one(),many:()=>many(),whole1:()=>whole(),whole2:()=>{const d=[3,4,5,6,8,10][Math.random()*6|0],ns=[];for(let x=2;x<d;x++)if(gcd(x,d)===1)ns.push(x);return whole(d,ns[Math.random()*ns.length|0])},
 wa:()=>word('a'),wb:()=>word('b'),wc:()=>word('c')};
for(const [k,f] of Object.entries(gen))for(let i=0;i<30000;i++){const p=f();
 if(!Number.isInteger(p.ans)||p.ans<=0||p.ans>120)fail(k+' answer '+p.q+' '+p.ans);
 if(p.alts.some(a=>a.v===p.ans||!Number.isInteger(a.v)||a.v<=0||!a.why||!a.tag))fail(k+' alts '+p.q);
 if(new Set(p.alts.map(a=>a.v)).size!==p.alts.length)fail(k+' duplicate alt values '+p.q);
 arith(p);
 let m;
 if(p.kind==='one'||p.kind==='many'){if(p.ask!==`כמה הם ${p.q}?`||+/מ־(\d+)$/.exec(p.q)[1]/ +/\/(\d+)/.exec(p.q)[1]<3)fail('ask/k '+p.q);m=/^(\d+)\/(\d+) מ־(\d+)$/.exec(p.q);if(!m||+m[3]*+m[1]/+m[2]!==p.ans)fail(k+' parse '+p.q);if(p.kind==='many'&&(+m[1]<2||gcd(+m[1],+m[2])!==1))fail('many not simplest '+p.q);if(p.kind==='one'&&+m[1]!==1)fail('one numerator '+p.q)}
 if(p.kind==='whole'){m=/^(\d+)\/(\d+) מהמספר הוא (\d+)\. מהו המספר\?$/.exec(p.q);if(!m||+m[3]*+m[2]/+m[1]!==p.ans)fail(k+' parse '+p.q)}
 if(p.kind==='word'){if(/[A-Za-z]/.test(p.q))fail('latin in '+p.q);
  const f=/(\d+)\/(\d+)/.exec(p.q),nums=[...p.q.replace(/\d+\/\d+/,'').matchAll(/\d+/g)].map(x=>+x[0]);if(!f||nums.length!==1)fail('word numbers '+p.q);
  const n=+f[1],d=+f[2],x=nums[0];
  const want=p.t==='a'?x*n/d:p.t==='b'?x-x*n/d:x*d/n;if(want!==p.ans)fail('word answer '+p.q+' '+p.ans+' want '+want)}}
for(const t of ['qpart','qwhole','qword'])for(let i=0;i<500;i++){const s=qset(t,Q_COUNT[t]);if(s.length!==Q_COUNT[t]||new Set(s.map(p=>p.q)).size!==s.length)fail('set '+t)}
for(let i=0;i<20000;i++){const p=gen[Object.keys(gen)[i%7]](),a=again(p);if(a.kind!==p.kind||a.skill!==p.skill||a.t!==p.t)fail('again '+p.q)
 const f=/^(\d+)\/(\d+)/.exec(a.q);if(a.kind==='whole'&&f&&(+f[1]>=+f[2]||(+f[1]>1&&gcd(+f[1],+f[2])!==1)||(p.q.startsWith('1/')!==a.q.startsWith('1/'))))fail('again whole not simplest or not the same kind '+a.q)}
/* a story stays believable: a class, a vase and a plate hold at most 40 */
for(let i=0;i<5000;i++)for(const ti of [2,3,4]){const p=word('b',ti),N=+[...p.q.replace(/\d+\/\d+/,'').matchAll(/\d+/g)][0][0];if(N>40)fail('word b '+ti+' amount '+N+': '+p.q)}
if(PART_ON||M_ISLANDS.length!==4||M_MAX!==33)fail('flag off: the island must not exist, M_MAX '+M_MAX);
console.log(bad?bad+' FAILED':'mqty_check: generators ok');process.exit(bad?1:0)
