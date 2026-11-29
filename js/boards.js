/* The class and grade boards for 'supabase' mode (docs/SIGNIN.md section 5, mock docs/mock/boards.html), loaded by
   js/main.js only when state.js NEW is true; otherwise the old board is shown, unchanged.
   One screen, two tabs "הכיתה" / "השכבה" (the grade tab only when the grade board has rows: the trial class has no
   grade). A row: rank, the name (first name and letter, only the first name is ever cut), on the grade board the
   class as its own tag, the points. Up to 10 rows; the pupil's own row has a gold outline and, when it is not among
   them, comes under a thin line with its rank. No surname, no code, nothing else about another child.
   Weekly (docs/GRADES_V1.md "Weekly boards", 0012): when a tab's rows carry `week`, that tab ranks and shows this week's
   points, says so ("נקודות השבוע…"), lists only pupils with points this week, and an empty week says "השבוע רק התחיל";
   the class tab adds the points to the next place (by week) and the pupil's own all-time total. Rows without `week` (a
   server before 0012) give today's all-time board with today's title: an all-time number never sits under a weekly line.
   Every outside value is escaped; the DOM is replaced on each draw, with one listener on the new section. */
const ESC={'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'};
const esc=s=>{let o='';for(const c of String(s??''))o+=ESC[c]||c;return o};
// NEW (on the teacher-review list): the headings and tabs are the designer's (docs/mock/boards.html)
const T={hCls:'הכיתה שלנו',hGrade:'כל השכבה',tCls:'הכיתה',tGrade:'השכבה',tabs:'לוחות',loading:'טוענים את הטבלה…',back:'חזרה',
 empty:'עוד אין כאן נקודות. כל שלב מוסיף נקודות!',
 // weekly: the line is the designer's (docs/mock/boards.html); the rest NEW, on the teacher-review list
 week:'נקודות השבוע. מתחילים מחדש בכל יום ראשון.',weekStart:'השבוע רק התחיל. כל שלב מוסיף נקודות!',
 next:n=>`עוד ${n} נקודות למקום הבא`,total:n=>`סך הכול שלכם: ${n} נקודות`};
const TOP=10;
/* "נועה כ." -> the first name (may be cut) and " כ." (never cut); a name with no letter is the first name alone */
export function nameParts(n){n=String(n??'');const k=n.lastIndexOf(' '),t=k>0?n.slice(k+1):'';
 return t.endsWith('.')&&[...t].length<=3?[n.slice(0,k),t]:[n,'']}
const nm=n=>{const[f,l]=nameParts(n);return`<bdi class="bd-nm"><span class="bd-fn">${esc(f)}</span>${l?`<span class="bd-ln">&nbsp;${esc(l)}</span>`:''}</bdi>`};
const pts=x=>{const v=Number(x);return String(Number.isFinite(v)&&v>0?Math.floor(v):0)};
/* the rows to show: the first ten, and the pupil's own with its rank when it is further down. The rows come in place
   order; the place is the server's rank when it sends one (grade_board from 0011: ties share it, 1,2,2,4, and at most
   the top ten and the caller's own row come), else the row's position (class_board, and grade_board before 0011) */
const rankOf=(r,k)=>Number.isInteger(r&&r.rank)&&r.rank>0?r.rank:k+1;
export function pick(rows){const R=(Array.isArray(rows)?rows:[]).filter(r=>r&&typeof r==='object'),i=R.findIndex((r,k)=>k>=TOP&&r.me===true);
 return{top:R.slice(0,TOP).map((r,k)=>[r,rankOf(r,k)]),mine:i>=0?[R[i],rankOf(R[i],i)]:null}}
/* the tab is weekly when every row carries this week's points */
export const weekly=rows=>Array.isArray(rows)&&rows.length>0&&rows.every(r=>r&&Number.isInteger(r.week)&&r.week>=0);
/* a weekly tab: the top ten among pupils with points this week, ranked by week (ties share the place, 1,2,2,4) and,
   when the pupil is not among them, their own row with its place. grade_board sends its rows in place order with
   rank; class_board's rows are ordered here (week, then name). next: the points to the place above (class tab only) */
export function pickWeek(rows,cls){const R=rows.filter(r=>r&&typeof r==='object');
 const S=cls?[...R].sort((a,b)=>b.week-a.week||String(a.n).localeCompare(String(b.n),'he')):R;
 const place=r=>!cls&&Number.isInteger(r.rank)&&r.rank>0?r.rank:1+R.filter(x=>x.week>r.week).length;
 const top=S.filter((r,k)=>r.week>0&&!(!cls&&k>=TOP&&r.me===true)).slice(0,TOP).map(r=>[r,place(r)]);
 const me=S.find(r=>r.me===true)||null,inTop=!!me&&top.some(([r])=>r===me);
 const above=me?R.filter(x=>x.week>me.week).map(x=>x.week):[];
 return{top,mine:me&&!inTop&&top.length?[me,place(me)]:null,me,next:cls&&me&&above.length&&top.length?Math.min(...above)-me.week:0}}   // a tie gives the place above
const row=([r,k],grade,wk)=>`<li${r.me===true?' class="me" aria-current="true"':''}><span class="bd-rk">${k}</span><span class="bd-nmc">${nm(r.n)}${grade&&r.cls?`<span class="bd-cl">${esc(r.cls)}</span>`:''}</span><span class="bd-pt" dir="ltr">${pts(wk?r.week:r.pts)}</span></li>`;
/* host: the game's view. o: {rows, grade, tab ('class'|'grade'), err, onTab(tab)}. rows null: still loading */
export function show(host,o){
 if(!document.querySelector('link[href="css/boards.css"]'))for(const h of['css/ds.css','css/boards.css'])if(!document.querySelector(`link[href="${h}"]`)){const l=document.createElement('link');l.rel='stylesheet';l.href=h;document.head.appendChild(l)}
 const hasGrade=Array.isArray(o.grade)&&o.grade.length>0,tab=o.tab==='grade'&&hasGrade?'grade':'class',R=tab==='grade'?o.grade:o.rows;
 const sec=document.createElement('section');sec.className='scr bd wi-root';sec.dir='rtl';sec.lang='he';
 let body;
 if(!Array.isArray(R))body=`<p class="bd-msg" role="status">${esc(o.err||T.loading)}</p>`;
 else if(!R.length)body=`<p class="bd-msg">${T.empty}</p>`;
 let foot='',note='';const G=tab==='grade',W=weekly(R);
 if(W){const p=pickWeek(R,!G);note=`<p class="bd-note">${T.week}</p>`;
  body=p.top.length?`<ol class="bd-list">${p.top.map(x=>row(x,G,true)).join('')}</ol>`:`<p class="bd-msg">${T.weekStart}</p>`;
  const more=[p.next?T.next(p.next):'',!G&&p.me?T.total(pts(p.me.pts)):''].filter(Boolean);
  if(p.mine||more.length)foot=`<div class="bd-mine">${p.mine?`<hr class="bd-sep"><ol class="bd-list" start="${p.mine[1]}">${row(p.mine,G,true)}</ol>`:''}${more.map(t=>`<p class="bd-more">${esc(t)}</p>`).join('')}</div>`}
 else if(Array.isArray(R)&&R.length){const p=pick(R);body=`<ol class="bd-list">${p.top.map(x=>row(x,G)).join('')}</ol>`;
  // my own row, when further down, stays on screen under the list (outside the part that scrolls)
  if(p.mine)foot=`<div class="bd-mine"><hr class="bd-sep"><ol class="bd-list" start="${p.mine[1]}">${row(p.mine,G)}</ol></div>`}
 sec.innerHTML=`<div class="bd-top"><button type="button" class="wi-btn wi-btn--quiet bd-back" data-a="nav" data-to="map" aria-label="${T.back}">→</button></div>
  <h2 class="bd-h">${tab==='grade'?T.hGrade:T.hCls}</h2>${note}
  ${hasGrade?`<div class="bd-tabs" role="tablist" aria-label="${T.tabs}">${[['class',T.tCls],['grade',T.tGrade]].map(([k,t])=>`<button type="button" role="tab" class="bd-tab${k===tab?' on':''}" data-bt="${k}" aria-selected="${k===tab}">${t}</button>`).join('')}</div>`:''}
  <div class="bd-mid">${body}</div>${foot}`;
 sec.addEventListener('click',e=>{const b=e.target.closest('[data-bt]');if(b&&b.dataset.bt!==tab&&typeof o.onTab==='function')o.onTab(b.dataset.bt)});
 host.replaceChildren(sec);
 return sec}
