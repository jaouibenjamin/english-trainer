/* teacher.html: the preview of a level built from her request, at status 'check' (docs/CONTENT_ENGINE.md section 1, the
   second of the three gates). She reads every word exactly as the class will get it, sees what we wrote ourselves
   (marked, for her check: CLAUDE.md, "the teacher's material is the source of truth"), and either confirms her words or
   says what to fix. Loaded by js/teacher_upload.js only when she opens a preview.

   The calls (docs/CONTENT_API.md): teacher_level {p_id, p_ver} returns the level (docs/CONTENT_FORMAT.md) or null;
   teacher_level_confirm {p_id, p_ver} confirms it; teacher_level_fix {p_id, p_ver, p_note} sends her note and the request
   goes back to 'new' for a new version (a server without it yet answers 404: she is told to write to the owner). Both
   answer e:'state' when this is not the newest version or the request moved on: the list is refreshed then. Everything from the level is
   text: textContent only, never markup. */
const NOTE=500;
const STALE='השלב הזה כבר עודכן או שאינו מחכה לבדיקה. הנה הרשימה המעודכנת.';
/* her note as the server takes it (docs/CONTENT_API.md, app.plain_text in 0020): line breaks and tabs become spaces;
   the invisible characters it refuses are dropped (controls, soft hyphen, Arabic letter mark, Mongolian variation
   selectors, zero-width and direction marks and isolates, the emoji variation selector U+FE0F that iPhone emoji carry,
   the byte-order mark, interlinear annotation marks, tag characters); NFC; single spaces, trimmed; 500 characters
   counted as characters, not code units (review of #249: S1, N2) */
export const clean=t=>[...String(t).replace(/[\t\n\r\u2028\u2029]/g,' ')
 .replace(/[\u0000-\u001f\u007f-\u009f\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b-\u200f\u202a-\u202e\u2060-\u2069\u2800\u3164\ufe00-\ufe0f\ufeff\uffa0\ufff9-\ufffb\u{E0000}-\u{E01EF}]/gu,'')
 .normalize('NFC').replace(/\s+/g,' ').trim()].slice(0,NOTE).join('');
/* no web addresses in her note: the server refuses them (it gets its own words, not "try again") */
export const hasUrl=t=>/www\.|:[/]{2}|[a-z0-9-]+\.[a-z]{2,}[/\u2215\u2044]/i.test(String(t).normalize('NFKC'));   // ":" and two slashes, or an address without its scheme ("x.com/abc", 0022) (each slash written as a class: tests/remote_guard.py reads a double slash as an address)
const ERR={forbidden:'אין לך הרשאה לשלב הזה.',state:'השלב כבר לא מחכה לבדיקה (אולי כבר אושר או עודכן). רעננו את הרשימה.',
 input:'משהו לא תקין בבקשה. נסו שוב.',net:'אין חיבור לאינטרנט. נסו שוב.',server:'משהו השתבש. נסו שוב.'};
const el=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e};
const str=(x,max)=>typeof x==='string'&&x.length>0&&[...x].length<=max;

/* the level as she may read it: its shape only (the server and the builder check its rules; this page shows text, so a
   wrong character cannot do harm, only a wrong shape could break the screen). Null when it is not a level */
export function shape(L,id,ver){
 if(!L||typeof L!=='object'||Array.isArray(L)||L.id!==id||L.ver!==ver||!str(L.title,40)||!Array.isArray(L.items)||!L.items.length||L.items.length>60)return null;
 const items=[];
 for(const it of L.items){if(!it||typeof it!=='object'||!str(it.en,40)||!str(it.he,40)||typeof it.ours!=='boolean')return null;
  if(it.sentence!=null&&!str(it.sentence,160))return null;
  items.push({en:it.en,he:it.he,sentence:typeof it.sentence==='string'?it.sentence:'',src:typeof it.src==='string'?it.src.slice(0,20):'',ours:it.ours})}
 return{title:L.title,items}}

/* opens under her request's card c; q is the request (my_requests: id, level {id, ver}); x: {auth, epoch(), done(msg)} */
export function open(c,q,x){
 const{auth}=x,e=x.epoch(),lv=q.level;
 const box=el('section','pv');box.setAttribute('aria-label','בדיקת השלב');c.append(box);
 const said=el('p','said');said.setAttribute('role','status');
 const fail=r=>!r?'':r.status===0?ERR.net:r.j&&typeof r.j.e==='string'&&ERR[r.j.e]||ERR.server;
 box.append(el('p',null,'טוען את השלב…'));
 (async()=>{
  const r=await auth.write('/rest/v1/rpc/teacher_level',{p_id:lv.id,p_ver:lv.ver});if(e!==x.epoch()||!r||!box.isConnected)return;
  const L=r.status===200?shape(r.j,lv.id,lv.ver):null;
  box.replaceChildren();
  if(!L){box.append(el('p','warn',r.status!==200?fail(r):r.j==null?'השלב עוד לא מוכן לבדיקה. נסו שוב מאוחר יותר.':'השלב הזה לא נטען כמו שצריך. ספרו למנהל המערכת.'));return}
  const ours=L.items.filter(i=>i.ours).length;
  box.append(el('h3',null,L.title),
   el('p','pvlead','כך יקבלו התלמידים את המילים. בדקו שכל מילה ותרגום כתובים בדיוק כמו בחומר שלך.'));
  if(ours)box.append(el('p','pvours',`${ours} מהשורות נכתבו על ידינו (מסומנות). בדקו אותן במיוחד.`));
  const sc=el('div','scroll'),t=el('table','pvt'),hd=el('thead'),hr=el('tr');
  for(const h of['אנגלית','עברית'])hr.append(el('th',null,h));hd.append(hr);t.append(hd);
  /* two columns, to fit a phone: the English word with its example sentence under it, the Hebrew with our mark under it */
  const tb=el('tbody');
  for(const it of L.items){const tr=el('tr',it.ours?'ours':null);
   const en=el('td','en');en.dir='ltr';en.append(el('b',null,it.en));if(it.sentence)en.append(el('span','sent',it.sentence));
   const he=el('td','he');he.append(el('b',null,it.he));if(it.ours)he.append(el('span','mk','נכתב על ידינו'));
   tr.append(en,he);tb.append(tr)}
  t.append(tb);sc.append(t);box.append(sc,el('p','note',`${L.items.length} מילים.`));
  /* her answer: confirm (asked twice), or a note of what to fix */
  const row=el('div','pvbtns');
  const yes=el('button',null,'המילים שלי נכונות');yes.type='button';
  const fix=el('button','quiet','יש מה לתקן');fix.type='button';
  row.append(yes,fix);box.append(row,said);
  let armed=false;
  yes.addEventListener('click',async()=>{if(!armed){armed=true;yes.textContent='לאשר? לחצו שוב';said.textContent='אחרי האישור, מנהל המערכת יוכל לפתוח את השלב לכיתה.';
    setTimeout(()=>{if(yes.isConnected&&armed){armed=false;yes.textContent='המילים שלי נכונות'}},5000);return}
   yes.disabled=fix.disabled=true;
   const w=await auth.write('/rest/v1/rpc/teacher_level_confirm',{p_id:lv.id,p_ver:lv.ver});if(e!==x.epoch()||!w)return;
   if(w.status===200&&w.j&&w.j.ok===true)return x.done('תודה! אישרת את המילים. מנהל המערכת יפתח את השלב לכיתה.');
   if(w.status===200&&w.j&&w.j.e==='state')return x.done(STALE);
   yes.disabled=fix.disabled=false;armed=false;yes.textContent='המילים שלי נכונות';said.textContent=fail(w)});
  fix.addEventListener('click',()=>{fix.hidden=true;
   const f=el('div','fld'),lb=el('label',null,'מה לתקן? (למשל: "classroom" צריך להיות "כיתת לימוד")'),ta=el('textarea');
   ta.id='pv-fix-'+lv.id;lb.htmlFor=ta.id;ta.maxLength=NOTE;ta.rows=3;
   const go=el('button',null,'שליחת התיקון');go.type='button';go.disabled=true;
   ta.addEventListener('input',()=>{go.disabled=!clean(ta.value)});
   f.append(lb,ta,go);row.after(f);ta.focus();
   go.addEventListener('click',async()=>{const note=clean(ta.value);if(!note)return;
    if(hasUrl(note)){said.textContent='בלי כתובות אתרים בהערה, בבקשה: כתבו במילים מה לתקן.';return}go.disabled=yes.disabled=true;
    const w=await auth.write('/rest/v1/rpc/teacher_level_fix',{p_id:lv.id,p_ver:lv.ver,p_note:note});if(e!==x.epoch()||!w)return;
    if(w.status===200&&w.j&&w.j.ok===true)return x.done('קיבלנו את התיקון. נעדכן כאן כשהשלב המתוקן יהיה מוכן לבדיקה.');
    if(w.status===404){f.remove();said.textContent='אי אפשר לשלוח תיקון מכאן עדיין. כתבו למנהל המערכת מה לתקן.';yes.disabled=false;return}
    if(w.status===200&&w.j&&w.j.e==='state')return x.done(STALE);
    go.disabled=yes.disabled=false;said.textContent=fail(w)})});
 })();
 return box}
