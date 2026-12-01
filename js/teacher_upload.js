/* teacher.html: a request for a new level from this week's material, and the list of her requests (docs/CONTENT_ENGINE.md
   section 1, docs/PHASE4.md section C "The request"). Behind its own switch on top of ?tsb=1: ?tup=1 on her device
   (?tup=0 removes it). js/teacher.js loads this module only then, once she is signed in, and calls mount().

   The calls (agreed with the backend engineer; the server is the gate for every rule, this page only spares her a
   round trip): my_scopes (where and what she may ask for), request-upload (the request and one signed upload URL per
   file), a PUT of each file's bytes to its URL, request-submit (the server checks a copy of each file), my_requests (her
   list), request_cancel. Every RPC is a POST with a JSON body ({} when it takes nothing), as js/teacher.js's own. Every value from the server is put in with textContent. Nothing she picks is kept on the
   device, and her files are read only to check their first bytes and to send them. */
const SUBJ={en:'אנגלית',math:'חשבון',he:'לשון',sci:'מדעים'};   // the level format's codes; phase 1 offers what my_scopes gives (en)
const STATE={draft:'לא נשלחה עד הסוף',new:'נשלחה',seen:'נקראה',building:'בבנייה',check:'מוכנה לבדיקה שלך',released:'שוחררה',declined:'נדחתה',withdrawn:'הוסרה מהמשחק',cancelled:'בוטלה'};   // the backend's statuses (#238)
const MAX_FILES=5,MAX_BYTES=10*1024*1024,PAGES=200,NOTE=500;
const KINDS=[['application/pdf',[0x25,0x50,0x44,0x46,0x2d]],['image/png',[0x89,0x50,0x4e,0x47,0x0d,0x0a,0x1a,0x0a]],['image/jpeg',[0xff,0xd8,0xff]]];
const ERR={input:'משהו בבקשה לא תקין. בדקו את השדות ונסו שוב.',forbidden:'אין לך הרשאה לבקש לכיתה או למקצוע האלה.',scope:'אין לך הרשאה לבקש לכיתה או למקצוע האלה.',
 day_cap:'הגעת ל־5 בקשות היום. אפשר לשלוח שוב מחר.',month_cap:'הגעת ל־20 בקשות החודש.',brake:'תיבת הבקשות מלאה כרגע. פנו למנהל המערכת.',
 week:'אי אפשר לבקש לשבוע הזה. בחרו שבוע אחר.',empty:'צריך לצרף קובץ או לכתוב אילו עמודים.',type:'אפשר לשלוח רק PDF,‏ JPEG או PNG.',size:'קובץ גדול מ־10MB.',count:'אפשר לשלוח עד 5 קבצים.',state:'כבר אי אפשר לבטל את הבקשה הזו.',
 net:'אין חיבור לאינטרנט. נסו שוב.',server:'משהו השתבש. נסו שוב.'};
const FILE_ERR={type:'הקובץ אינו PDF,‏ JPEG או PNG',size:'הקובץ גדול מדי',missing:'הקובץ לא הגיע'};

/* the file's kind by its first bytes, not by its name: the server checks the same way */
export async function kindOf(file){
 let b;try{b=new Uint8Array(await file.slice(0,8).arrayBuffer())}catch(e){return null}
 for(const[t,sig]of KINDS)if(sig.every((x,i)=>b[i]===x))return t;
 return null}
/* the Sundays of this week and the next four, as 'YYYY-MM-DD' (Israel's week starts on Sunday) */
export function weeks(now){const d=new Date(now);d.setHours(12,0,0,0);d.setDate(d.getDate()-d.getDay());
 const out=[];for(let k=0;k<5;k++){const x=new Date(d);x.setDate(d.getDate()+7*k);out.push(x.getFullYear()+'-'+String(x.getMonth()+1).padStart(2,'0')+'-'+String(x.getDate()).padStart(2,'0'))}return out}
const dm=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(String(s||''));return m?(+m[3])+'.'+(+m[2]):''};
const txt=x=>x==null?'':String(x);
/* an RPC that returns rows: a POST, read as rows (null when there is no session, or it changed meanwhile) */
const rows=async(auth,fn)=>{const r=await auth.write('/rest/v1/rpc/'+fn,{});if(!r)return null;return r.status===200&&Array.isArray(r.j)?{rows:r.j}:{error:r.status===0?'net':'server'}};
const el=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e};

export function mount(o){
 const{auth,put,host,now}=o;
 let epoch=0,busy=false,picked=[],scopes=[];
 /* a request whose file did not go (a flaky network): its draft is used again when she sends the same thing, so a retry
    does not cost her another of her 5 requests a day (review of #240). Only within the signed URLs' life (2 h, kept
    under 100 minutes here); anything changed is a new request, and the old draft goes with the nightly cleanup. */
 let draft=null;
 const sigOf=body=>JSON.stringify([body,picked.map(f=>[f.file.name,f.file.size,f.file.lastModified])]);
 const sec=el('section','req');sec.id='req';
 const h=el('h2',null,'בקשה לשלב חדש מהחומר של השבוע');
 /* the rule, first and plain (docs/CONTENT_ENGINE.md section 5) */
 const rule=el('p','warn rule','שולחים רק דפים ריקים: בלי שמות של ילדים, בלי תמונות של ילדים ובלי כתב יד.');
 const form=el('form','reqform');form.noValidate=true;
 const field=(label,ctl,id,hint)=>{const w=el('div','fld');const l=el('label',null,label);l.htmlFor=id;ctl.id=id;w.append(l,ctl);if(hint){const s=el('small','hint',hint);s.id=id+'-hint';ctl.setAttribute('aria-describedby',s.id);w.append(s)}return w};
 const scopeSel=el('select'),subjSel=el('select'),weekSel=el('select');
 const pages=el('input');pages.type='text';pages.maxLength=PAGES;pages.autocomplete='off';pages.placeholder='למשל: Fantastic 5, עמודים 12 עד 14';
 const note=el('textarea');note.maxLength=NOTE;note.rows=3;
 const files=el('input','vh');files.type='file';files.multiple=true;files.accept='.pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png';files.tabIndex=-1;
 /* the browser's own file control speaks its own language ("Choose Files"): a Hebrew button opens it (review of #240) */
 const pick=el('button','quiet pickbtn','בחירת קבצים');pick.type='button';pick.addEventListener('click',()=>files.click());
 const count=el('span','pickn','עוד לא נבחרו קבצים');
 const list=el('ul','files');list.setAttribute('aria-live','polite');
 const ok=el('input');ok.type='checkbox';ok.id='req-ok';
 const okl=el('label','okl','בדקתי: הדפים ריקים, בלי שמות, בלי תמונות של ילדים ובלי כתב יד.');okl.htmlFor='req-ok';
 const okw=el('div','okrow');okw.append(ok,okl);
 const send=el('button',null,'שליחת הבקשה');send.type='submit';
 const said=el('p','said');said.setAttribute('role','status');
 form.append(field('כיתה או שכבה',scopeSel,'req-scope'),field('מקצוע',subjSel,'req-subj'),field('לאיזה שבוע',weekSel,'req-week'),
  field('עמודים',pages,'req-pages','עד 200 תווים. אפשר לשלוח רק עמודים, בלי קבצים.'),field('הערה (רק לצוות)',note,'req-note','עד 500 תווים.'),
  (()=>{const f=field('קבצים',files,'req-files','עד 5 קבצים: PDF,‏ JPEG או PNG, עד 10MB כל אחד. קובץ Word: "שמירה בשם" ← PDF.');const r=el('div','pickrow');r.append(pick,count);f.insertBefore(r,files);pick.setAttribute('aria-describedby','req-files-hint');return f})(),list,okw,send,said);
 const lh=el('div','bar');const l2=el('h2',null,'הבקשות שלי');const again=el('button','small','רענון');again.type='button';lh.append(l2,again);
 const reqs=el('div','reqs');const lsaid=el('p','said');lsaid.setAttribute('role','status');
 sec.append(h,rule,form,lh,lsaid,reqs);host.append(sec);

 const say=t=>{said.textContent=t};
 const fail=r=>!r?'':r.status===0?ERR.net:r.j&&typeof r.j.e==='string'&&ERR[r.j.e]||ERR.server;
 function fillScopes(){scopeSel.replaceChildren();for(const[k,s]of scopes.entries()){const op=el('option',null,txt(s.label));op.value=String(k);scopeSel.append(op)}fillSubj()}
 function fillSubj(){const s=scopes[+scopeSel.value];subjSel.replaceChildren();for(const x of(s&&Array.isArray(s.subjects)?s.subjects:[]))if(SUBJ[x]){const op=el('option',null,SUBJ[x]);op.value=x;subjSel.append(op)}}
 weekSel.replaceChildren(...weeks(now()).map((w,k)=>{const op=el('option',null,(k===0?'השבוע':k===1?'השבוע הבא':'השבוע של')+' ('+dm(w)+')');op.value=w;return op}));
 scopeSel.addEventListener('change',fillSubj);
 function drawFiles(){list.replaceChildren();for(const[k,f]of picked.entries()){const li=el('li',f.bad?'bad':null);
  li.append(el('span','fn',f.file.name),el('span','fs',(f.file.size/1048576).toFixed(1)+'MB'+(f.bad?' · '+f.bad:'')));
  const x=el('button','small quiet','הסרה');x.type='button';x.setAttribute('aria-label','הסרת '+f.file.name);x.addEventListener('click',()=>{picked.splice(k,1);drawFiles()});li.append(x);list.append(li)}
  count.textContent=picked.length?`נבחרו ${picked.length} קבצים`:'עוד לא נבחרו קבצים';
  ready()}
 files.addEventListener('change',async()=>{const add=[...files.files];files.value='';
  for(const f of add){if(picked.length>=MAX_FILES){say(ERR.count);break}
   const t=await kindOf(f);picked.push({file:f,type:t,bad:!t?FILE_ERR.type:f.size>MAX_BYTES?FILE_ERR.size:f.size===0?FILE_ERR.missing:''})}
  drawFiles()});
 const ready=()=>{send.disabled=busy||!ok.checked||!scopes.length||!subjSel.value||picked.some(f=>f.bad)||(!picked.length&&!pages.value.trim())};
 for(const e of[ok,pages,subjSel,scopeSel])e.addEventListener('input',ready);ok.addEventListener('change',ready);

 form.addEventListener('submit',async ev=>{ev.preventDefault();ready();if(send.disabled)return;
  const e=epoch,s=scopes[+scopeSel.value];busy=true;ready();say('שולחים…');
  const body={scope:{kind:s.kind,id:s.id},subject:subjSel.value,week:weekSel.value,pages:pages.value.trim().slice(0,PAGES),note:note.value.trim().slice(0,NOTE),
   files:picked.map((f,k)=>({n:k+1,type:f.type,bytes:f.file.size}))};
  try{
   const sig=sigOf(body);
   if(!(draft&&draft.sig===sig&&now()-draft.at<100*60*1000)){
    draft=null;
    const r=await auth.write('/functions/v1/request-upload',body);if(e!==epoch||!r)return;
    if(!(r.status===200&&r.j&&r.j.ok===true&&typeof r.j.request_id==='string'))return say(fail(r));
    draft={sig,at:now(),id:r.j.request_id,ups:Array.isArray(r.j.uploads)?r.j.uploads:[],sent:new Set()}}
   const d=draft;
   for(const[k,f]of picked.entries()){if(d.sent.has(k+1))continue;const u=d.ups.find(x=>x&&x.n===k+1);
    say(`שולחים קובץ ${k+1} מתוך ${picked.length}…`);
    const ok_=u&&typeof u.url==='string'&&await put(u.url,f.file,f.type);if(e!==epoch)return;
    if(!ok_)return say(ERR.net+' הקבצים שכבר נשלחו לא יישלחו שוב.');   // not submitted: her files stay picked, and "send" again uses this draft
    d.sent.add(k+1)}
   const s2=await auth.write('/functions/v1/request-submit',{request_id:d.id});if(e!==epoch||!s2)return;
   if(s2.status!==0)draft=null;   // the server answered: this draft is done (sent, or refused for good)
   /* nothing usable arrived and no pages (docs/CONTENT_API.md): which files, and why */
   if(s2.status===200&&s2.j&&s2.j.ok===false&&s2.j.e==='empty'&&Array.isArray(s2.j.files)&&s2.j.files.length)
    return say('לא קיבלנו אף קובץ: '+s2.j.files.filter(x=>x&&x.ok===false).map(x=>{const f=picked[(+x.n||0)-1];return(f?f.file.name:'קובץ '+x.n)+' ('+(FILE_ERR[x.e]||'נדחה')+')'}).join(', ')+'. אפשר לבחור קבצים אחרים ולשלוח שוב.');
   if(!(s2.status===200&&s2.j&&s2.j.ok===true))return say(fail(s2));
   const badf=(Array.isArray(s2.j.files)?s2.j.files:[]).filter(x=>x&&x.ok===false);
   say(badf.length?'הבקשה נשלחה, אבל '+badf.map(x=>{const f=picked[(+x.n||0)-1];return(f?f.file.name:'קובץ '+x.n)+' ('+(FILE_ERR[x.e]||'נדחה')+')'}).join(', ')+' לא התקבלו.':'הבקשה נשלחה. נעדכן כאן כשהשלב יהיה מוכן לבדיקה שלך.');
   picked=[];pages.value='';note.value='';ok.checked=false;drawFiles();loadList()}
  finally{if(e===epoch){busy=false;ready()}}});

 async function loadList(done){const e=epoch;lsaid.textContent='טוען…';   // done: what to say once it is drawn (a cancel)
  const r=await rows(auth,'my_requests');if(e!==epoch||!r)return;
  if(r.error){lsaid.textContent='לא הצלחנו לטעון את הבקשות. נסו שוב.';return}
  lsaid.textContent=typeof done==='string'?done:r.rows.length?'':'עוד אין בקשות.';reqs.replaceChildren(...r.rows.map(row))}
 function row(q){const c=el('article','rq');
  const top=el('p','rqh');top.append(el('b',null,(SUBJ[q.subject]||txt(q.subject))+' · '+txt(q.scope_label)),el('span',null,' · השבוע של '+dm(q.week)));
  const st=el('p','rqs st-'+(STATE[q.status]?q.status:'x'),STATE[q.status]||txt(q.status));
  c.append(top,st);
  if(q.pages)c.append(el('p','rqp',txt(q.pages)));
  c.append(el('p','rqf',(+q.files||0)?`${+q.files} קבצים`:'בלי קבצים'));
  if(q.message)c.append(el('p','rqm',txt(q.message)));
  /* status 'check': the level built from it is ready for her to read and confirm (js/teacher_preview.js, loaded now) */
  const lv=q.level;
  /* level {id, ver, confirmed} (docs/CONTENT_API.md): confirmed, it waits for the owner to release it; not yet, she can check it */
  if(q.status==='check'&&lv&&lv.confirmed===true)c.append(el('p','rqok','אישרת את המילים. השלב ייפתח לכיתה כשמנהל המערכת ישחרר אותו.'));
  else if(q.status==='check'&&!lv)c.append(el('p','rqf','השלב עוד לא מוכן לבדיקה.'));   // review of #249, N1: no level, nothing to claim
  else if(q.status==='check'&&lv&&typeof lv.id==='string'&&/^lvl_[a-z0-9_]{3,30}$/.test(lv.id)&&Number.isInteger(lv.ver)&&lv.ver>0){
   const b=el('button','small','לבדוק את השלב');b.type='button';let box=null;
   b.addEventListener('click',()=>{if(box&&box.isConnected){box.remove();box=null;b.textContent='לבדוק את השלב';return}
    const g=epoch;b.disabled=true;import('./teacher_preview.js').then(m=>{if(g!==epoch)return;b.disabled=false;b.textContent='לסגור את הבדיקה';
     box=m.open(c,q,{auth,epoch:()=>epoch,done:msg=>loadList(msg)})}).catch(()=>{b.disabled=false;lsaid.textContent=ERR.net})});
   c.append(b)}
  if(q.can_cancel===true){let armed=false;const x=el('button','small quiet','ביטול הבקשה');x.type='button';
   x.addEventListener('click',async()=>{if(!armed){armed=true;x.textContent='לבטל? לחצו שוב';setTimeout(()=>{if(x.isConnected&&armed){armed=false;x.textContent='ביטול הבקשה'}},4000);return}
    const e=epoch;x.disabled=true;const r=await auth.write('/rest/v1/rpc/request_cancel',{p_id:q.id});if(e!==epoch||!r)return;
    if(r.status===200&&r.j&&r.j.ok===true)loadList('הבקשה בוטלה.');else{x.disabled=false;armed=false;x.textContent='ביטול הבקשה';lsaid.textContent=fail(r)}});
   c.append(x)}
  return c}
 again.addEventListener('click',()=>loadList());

 async function start(){const e=epoch;say('');
  const r=await rows(auth,'my_scopes');if(e!==epoch||!r)return;
  scopes=r.error?[]:r.rows.filter(s=>s&&(s.kind==='grade'||s.kind==='class')&&typeof s.id==='string'&&Array.isArray(s.subjects)&&s.subjects.some(x=>SUBJ[x]));
  if(!scopes.length)say(r.error?'לא הצלחנו לטעון. נסו שוב.':'עוד אין לך כיתה או מקצוע שאפשר לבקש עבורם. פנו למנהל המערכת.');
  fillScopes();ready();loadList()}
 start();
 /* she signed out, left or timed out: everything of hers goes, and an answer still on its way is dropped */
 return{clear(){epoch++;busy=false;picked=[];draft=null;sec.remove()}}}
