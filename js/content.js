/* Content as data (docs/CONTENT_ENGINE.md, phase 0): a released level is a versioned JSON file the game loads at run
   time, in place of a unit written into js/data.js. Behind a device switch (?content=1 once, ?content=0 to remove;
   SET.content in js/main.js): without it this file is never fetched and the built-in units are all there is.

   Where: content/released.json (the index) and content/levels/<id>.v<ver>.json (one level). Later the same two shapes
   come from the backend (my_levels(), level_items(id,ver)); only the two fetches change.
   The shape and its rules are agreed with the backend engineer (content/schema/level.v1.json, tools/level_check.py);
   this file checks the same rules again and drops a level that fails them, so a broken level is never shown.
   Text from a level is only ever set with textContent (and drawn on the slingshot's canvas). */
import {SET,saveSet} from './state.js';
const ID=/^lvl_[a-z0-9_]{3,30}$/,IID=/^[a-z0-9_]{1,20}$/,WEEK=/^[0-9]{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$/;
/* the patterns of content/schema/level.v1.json as they are (Hebrew with its vowel marks, maqaf, geresh and gershayim) */
const EN=/^[A-Za-z0-9 '\-.,?!]+$/,SENT=/^[A-Za-z0-9 '\-.,?!":;]+$/,SRC=/^[A-Za-z0-9\u05D0-\u05EA .\-/]+$/;
const HE=/^[0-9\u05B0-\u05BD\u05BF-\u05C2\u05C4\u05C5\u05C7\u05D0-\u05EA\u05F3\u05F4\u05BE '\-.,?!/()]+$/;
const TITLE=/^[A-Za-z0-9\u05B0-\u05BD\u05BF-\u05C2\u05C4\u05C5\u05C7\u05D0-\u05EA\u05F3\u05F4 '\-.,?!/():]+$/;
const LKEYS=new Set(['v','id','ver','kind','grade','subject','week','title','items']),IKEYS=new Set(['id','en','he','sentence','src','ours']);
const KEY='wi_lv:';   // localStorage: one released version per level, by id@ver

/* a string as the rules want it: trimmed, single inner spaces, NFC, within its length and character set */
const txt=(s,max,re)=>typeof s==='string'&&s.length>0&&[...s].length<=max&&s===s.trim()&&!/ {2}/.test(s)&&s===s.normalize('NFC')&&!s.includes('://')&&!s.toLowerCase().includes('www.')&&re.test(s);   // tools/level_check.py: nfc, spaces, url
const int=(n,a,b)=>Number.isInteger(n)&&n>=a&&n<=b;
/* the week: the Sunday the school week starts on, a real date ("2026-11-29") */
const week=w=>{if(typeof w!=='string'||!WEEK.test(w))return false;const d=new Date(w+'T12:00:00Z');return d.toISOString().slice(0,10)===w&&d.getUTCDay()===0};

/* one entry of the index: enough to show the card and fetch the level */
export function metaOk(m){return!!m&&typeof m==='object'&&ID.test(m.id)&&int(m.ver,1,1e6)&&int(m.grade,1,12)&&m.subject==='en'&&week(m.week)&&txt(m.title,40,TITLE)}

/* a whole level (v:1, kind "words"): every rule, or false. No key the format does not know (the checker rejects them too) */
export function levelOk(L){
 if(!L||typeof L!=='object'||Array.isArray(L)||Object.keys(L).some(k=>!LKEYS.has(k))||L.v!==1||L.kind!=='words'||!metaOk(L)||!Array.isArray(L.items)||L.items.length<4||L.items.length>40)return false;
 const ids=new Set(),ens=new Set();
 for(const it of L.items){if(!it||typeof it!=='object'||Array.isArray(it)||Object.keys(it).some(k=>!IKEYS.has(k)))return false;
  if(!IID.test(it.id)||ids.has(it.id))return false;ids.add(it.id);
  if(!txt(it.en,40,EN)||!txt(it.he,40,HE)||typeof it.ours!=='boolean')return false;
  const k=it.en.toLowerCase();   /* English only: lower case is case folding here */if(ens.has(k))return false;ens.add(k);
  if(it.sentence!=null&&!txt(it.sentence,120,SENT))return false;
  if(it.src!=null&&!txt(it.src,20,SRC))return false}
 return true}
/* a good level the slingshot can play: four different meanings for its four balloons (a rule of this game, not of the
   format: tools/level_check.py does not know it) */
export const playable=L=>levelOk(L)&&new Set(L.items.map(i=>i.he)).size>=4;

/* a fetched file as JSON: at most 32 KB, no leading byte-order mark (docs/CONTENT_FORMAT.md); NaN and Infinity are
   not JSON and fail here. A key given twice in one object cannot be seen after parsing: the builder and the database
   reject that */
export function parse(t){if(typeof t!=='string'||new TextEncoder().encode(t).length>32768||t.charCodeAt(0)===0xFEFF)return null;try{return JSON.parse(t)}catch(e){return null}}

/* the released levels this device can play (checked; a bad entry is left out) */
export async function released(){
 try{const r=await fetch('content/released.json',{cache:'no-cache'});if(!r.ok)return[];const j=parse(await r.text());
  return j&&j.v===1&&Array.isArray(j.levels)?j.levels.filter(metaOk):[]}catch(e){return[]}}

/* one level: from this device's store if it holds that version, else fetched, checked and kept (older versions of the
   same level dropped). Null when it cannot be had or fails a rule */
export async function level(m){if(!metaOk(m))return null;const k=KEY+m.id+'@'+m.ver;
 try{const s=JSON.parse(localStorage.getItem(k)||'null');if(levelOk(s)&&s.id===m.id&&s.ver===m.ver)return s}catch(e){}
 try{const r=await fetch('content/levels/'+m.id+'.v'+m.ver+'.json',{cache:'force-cache'});if(!r.ok)return null;const L=parse(await r.text());
  if(!levelOk(L)||L.id!==m.id||L.ver!==m.ver)return null;
  try{for(const x of Object.keys(localStorage))if(x.startsWith(KEY+m.id+'@'))localStorage.removeItem(x);localStorage.setItem(k,JSON.stringify(L))}catch(e){}
  return L}catch(e){return null}}

/* the level's words in the shape the word levels use ({en, he}); their history key is w:<en>, shared with the
   built-in units (js/state.js mark), so the daily review picks them up */
export const words=L=>L.items.map(it=>({en:it.en,he:it.he}));

/* this week's level: the newest released one (phase 0: one grade, one subject) */
export async function thisWeek(){const L=await released();return L.length?L.slice().sort((a,b)=>a.week<b.week?1:a.week>b.week?-1:b.ver-a.ver)[0]:null}

/* the device switch (?content=1 once, ?content=0 to remove it), read here and not in js/main.js: the map's first load
   carries nothing of this feature (tests/weight.py). True when the switch is on */
export function on(){try{const v=new URLSearchParams(location.search).get('content');if(v==='1'||v==='0'){SET.content=v==='1';saveSet()}}catch(e){}return SET.content===true}

/* the hub's card "המילים של השבוע" (js/hub.js passes its own helpers): on its own row under today's card, with the
   screen's side gutter; the level's title as text only, never in an attribute (the card is named by its own text) */
export async function card(h){if(!on())return;const w=await thisWeek();if(!w||!h.live())return;
 const row=h.el('div','hub__cardrow hub__cardrow--week'),k=h.btn('hub__card hub__card--week','cplay/'+w.id),t=h.el('span','hub__ct');
 row.style.paddingInline='22px';   // 16 px of gutter past the card's slant
 t.append(h.el('b',null,'המילים של השבוע'),h.el('small',null,w.title));k.append(h.el('span','hub__tag','השבוע'),h.pic(),t);row.appendChild(k);h.top.appendChild(row);h.fit()}
