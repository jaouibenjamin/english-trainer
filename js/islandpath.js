/* The island path of the new world (behind ?ds=1): the levels as stones on an island picture, the pupil's character
   standing on the current stone and travelling from stone to stone. Moved out of js/avatar.js so the map does not load
   it (the flag-on map's weight budget): js/avatar.js islandPath() checks the screen and the pictures, then loads this
   module and calls draw() with its own helpers. docs/DESIGN.md (Motion), docs/PATH_WALK.md. */
import {starsOf} from './state.js';
import {LEVEL_INFO} from './data.js';
import {stars as starRow} from './ui.js';
import {pathPoints,stone} from './worldpath.js';
import {ART} from './world_art.js';
import {canMove} from './avanim.js';

const SVGNS='http://www.w3.org/2000/svg';
function line(pts,here){const s=document.createElementNS(SVGNS,'svg');s.setAttribute('class','w-line');s.setAttribute('viewBox','0 0 100 100');
 s.setAttribute('preserveAspectRatio','none');s.setAttribute('aria-hidden','true');s.setAttribute('focusable','false');
 const part=(a,b,c)=>{if(b<=a)return;const p=document.createElementNS(SVGNS,'polyline');p.setAttribute('class','w-line__'+c);
  p.setAttribute('points',pts.slice(a,b+1).map(q=>q[0]+','+q[1]).join(' '));s.appendChild(p)};
 part(0,here,'lit');part(here,pts.length-1,'dim');return s}
const STARS_HE=['עוד לא שיחקתם','כוכב אחד','שני כוכבים','שלושה כוכבים'];
const WALK_MS=450;          // a tap: the whole walk to the tapped stone, however many stones (the level opens when it ends)
const STEP_MS=560;          // arriving: one hop per stone, when the current stone moved on since the last visit
const HOP=16;               // px: how high a hop goes
/* The character walks only on the path (the owner's wish: you see it travel from stone to stone when a level is
   finished and the next one opens). Its picture: the full-body still ('walk/<id>' in
   js/world_art.js, assets/al/walk/), or the waist-up still if that file fails. The device remembers, per pupil and island, the stone
   it last showed (localStorage wi_walk; nothing else, never sent): coming back with the current stone further on, the
   character starts on the old stone and hops along the path to the new one. Calm or reduced motion: it is simply there. */
const WALK_KEY='wi_walk';
const shownAt=k=>{try{const o=JSON.parse(localStorage.getItem(WALK_KEY));return o&&typeof o==='object'&&Number.isInteger(o[k])?o[k]:null}catch(e){return null}};
const keepAt=(k,v)=>{try{const o=JSON.parse(localStorage.getItem(WALK_KEY));const m=o&&typeof o==='object'&&!Array.isArray(o)?o:{};m[k]=v;localStorage.setItem(WALK_KEY,JSON.stringify(m))}catch(e){}};
/* docs/PATH_WALK.md: the angled diorama of the English island (it replaces bg/english on the path) and, for six
   characters, a 5 s clip of each walking leg, recorded on that picture with a locked camera. A stone is where the
   character's feet are, in percent of the picture, with the character's scale there (the far stones are smaller). */
const DIO={english:{pic:ART['path/island-english'],stones:[[44,66.9,1],[53.7,51.8,.86],[60.2,38.3,.76],[71.8,25.8,.66]]},
 math:{pic:ART['path/island-math'],stones:[[48.6,69.8,1],[50.2,43.1,.8],[61.3,22.7,.64]]}};   // Fraction Bay: one diorama for its four islands
export const KINDS=['english','math'];   // the worlds draw() knows (js/avatar.js mathPath checks it: an older copy of this file knows only English)
/* Fraction Bay's path pictures, fetched ahead from its map when the page is idle (js/main.js), so a Fraction Bay island
   opens straight onto its path; artOk() says they are in and decoded. English does the same from js/avatar.js. */
const warmed={};
export function warm(kind){if(warmed[kind])return warmed[kind].done;const d=DIO[kind];if(!d||!d.pic)return Promise.resolve(false);
 const w={ok:false,done:null,imgs:[]};warmed[kind]=w;
 w.done=Promise.all([d.pic,ART['ui/stone-done'],ART['ui/stone-current']].map(src=>{const im=new Image();im.decoding='async';im.fetchPriority='low';im.src=src;w.imgs.push(im);return im.decode().then(()=>true,()=>false)}))
  .then(a=>{w.ok=a.every(Boolean);if(!w.ok)delete warmed[kind];return w.ok});
 return w.done}
/* the child went elsewhere (a level, another world) before the pictures were in: what is still loading is dropped, so
   it does not compete with the level's own pictures; the next visit to the map fetches it again */
export function unwarm(kind){const w=warmed[kind];if(!w||w.ok)return;for(const im of w.imgs)if(!im.complete)im.removeAttribute('src');delete warmed[kind]}
export const artOk=kind=>!!(warmed[kind]&&warmed[kind].ok);
/* in, or arriving within ms (a link straight onto an island): else today's list stays for this visit */
export function artReady(kind,ms){if(artOk(kind))return Promise.resolve(true);return Promise.race([warm(kind),new Promise(r=>setTimeout(()=>r(false),ms))])}
const CLIPS={
 'english-boy-cap-12':'assets/al/path/english-boy-cap-12.hf_20261129_213318_a7d82f3d-04b6-407f-af8e-122517e09135.mp4',
 'english-boy-cap-23':'assets/al/path/english-boy-cap-23.hf_20261129_213322_04904d96-bdb9-45d6-b18f-31ea908ac678.mp4',
 'english-boy-cap-34':'assets/al/path/english-boy-cap-34.hf_20261129_213318_be361c51-373f-4808-829f-7a91157e8afa.mp4',
 'english-boy-curls-12':'assets/al/path/english-boy-curls-12.hf_20261129_213319_293a6245-588c-4110-9f38-62da74d071fa.mp4',
 'english-boy-curls-23':'assets/al/path/english-boy-curls-23.hf_20261129_213318_86d731f8-88d2-4c08-9e47-ec5b3e4ddaf3.mp4',
 'english-boy-curls-34':'assets/al/path/english-boy-curls-34.hf_20261129_213319_c9c7f097-5a3b-43a9-867d-8ecad39c6ec0.mp4',
 'english-cat-12':'assets/al/path/english-cat-12.hf_20261129_213322_1f735c0b-4f62-41cd-b501-728472f0b276.mp4',
 'english-cat-23':'assets/al/path/english-cat-23.hf_20261129_213319_f3910a88-3e75-4316-be08-22c1ffd21321.mp4',
 'english-cat-34':'assets/al/path/english-cat-34.hf_20261129_213318_1a743f28-ae12-4f4c-8b01-9b404867e85c.mp4',
 'english-fox-12':'assets/al/path/english-fox-12.hf_20261129_211946_a3717961-b309-4f5f-840b-5924c700d2b2.mp4',
 'english-fox-23':'assets/al/path/english-fox-23.hf_20261129_211945_32462784-0342-4b0a-bc9e-26a71ba1cd9e.mp4',
 'english-fox-34':'assets/al/path/english-fox-34.hf_20261129_212210_4365e356-84e2-4732-87b6-600df8b2c76b.mp4',
 'english-girl-braids-12':'assets/al/path/english-girl-braids-12.hf_20261129_214226_63ab7714-1e6f-4141-9256-2125bf0e5229.mp4',
 'english-girl-braids-23':'assets/al/path/english-girl-braids-23.hf_20261129_214225_fc2ec9ae-f574-4b30-b788-0c15c67b73d3.mp4',
 'english-girl-braids-34':'assets/al/path/english-girl-braids-34.hf_20261129_214225_e0d4cb91-4aed-445c-b7a7-7c993d624288.mp4',
 'english-girl-curls-12':'assets/al/path/english-girl-curls-12.hf_20261129_213318_7c1ba9b9-c7bc-4d58-a3fa-e8ce12d916a9.mp4',
 'english-girl-curls-23':'assets/al/path/english-girl-curls-23.hf_20261129_213318_f042588c-3a70-4848-9d54-e4c6cee6161c.mp4',
 'english-girl-curls-34':'assets/al/path/english-girl-curls-34.hf_20261129_213318_3405b97f-4159-4cf1-b9a8-9534730095dd.mp4',
 'math-boy-cap-12':'assets/al/path/math-boy-cap-12.hf_20261129_213326_3eb79426-a867-410c-a2cd-c6c5405b5070.mp4',
 'math-boy-cap-23':'assets/al/path/math-boy-cap-23.hf_20261129_213323_cab753e3-ab2b-41ce-be74-21737d3fc84f.mp4',
 'math-boy-curls-12':'assets/al/path/math-boy-curls-12.hf_20261129_213323_9a44218a-4f83-4e9c-9149-b156f84cbba6.mp4',
 'math-boy-curls-23':'assets/al/path/math-boy-curls-23.hf_20261129_213323_f024c565-9038-47d3-9ae3-d8d5548e0c6e.mp4',
 'math-cat-12':'assets/al/path/math-cat-12.hf_20261129_213323_2e885d7b-4c9f-42f8-a1bd-f903395d531f.mp4',
 'math-cat-23':'assets/al/path/math-cat-23.hf_20261129_213323_caf2d9a8-3973-4aac-8365-af2983201698.mp4',
 'math-fox-12':'assets/al/path/math-fox-12.hf_20261129_213323_4a01cd84-f0fa-4344-af7f-807f097b4887.mp4',
 'math-fox-23':'assets/al/path/math-fox-23.hf_20261129_213324_0c455c99-bd95-43dd-b84c-bec6e854fc7d.mp4',
 'math-girl-braids-12':'assets/al/path/math-girl-braids-12.hf_20261129_213324_bd7381af-649d-4e1f-ac90-af248aab1e2b.mp4',
 'math-girl-braids-23':'assets/al/path/math-girl-braids-23.hf_20261129_213324_0c663d6a-97f9-4f83-b27a-a99bbdb8475f.mp4',
 'math-girl-curls-12':'assets/al/path/math-girl-curls-12.hf_20261129_213325_e46ad3d5-dc7f-4283-9f4e-2a4cd4e78f94.mp4',
 'math-girl-curls-23':'assets/al/path/math-girl-curls-23.hf_20261129_213325_01105c32-d9b7-4fd8-ab9d-31e5e6243e97.mp4'};
/* the character's height at scale 1, in percent of the picture: the kids 11.7, the others 10.8 (docs/PATH_WALK.md).
   The walker file is 192 x 256 with its feet 8 px above the bottom and about 10 px over the head: 238 of its 256 px
   are the figure. */
const tall=av=>/^(girl|boy)-/.test(av)?11.7:10.8,FIG=238/256;
const START_MS=1500;   // a clip that has not started playing by then: the hop instead
/* no clip when the device asks for less: reduced motion or calm (canMove), data saving, or a slow link */
const lean=()=>{try{const c=navigator.connection;return !!c&&(c.saveData===true||['slow-2g','2g','3g'].includes(c.effectiveType))}catch(e){return false}};

export function draw(x){
 const {sec,list,i,go,live,id,me,el,pic}=x,kind=x.kind==='math'?'math':'english';
 /* English: the island of js/data.js. Fraction Bay: its levels come ready from js/math.js pathLevels() (name, sub-line
    and stars as in its list), and its levels open at mplay/ */
 const lv=kind==='math'?x.levels.map(q=>({t:q.t,s:q.s,L:{name:q.name,sub:q.sub}})):i.levels.map(([t])=>({t,s:starsOf(i.id,t),L:LEVEL_INFO[t]}));
 const R=kind==='math'?'mplay/':'play/';
 const next=lv.findIndex(q=>!q.s),here=next<0?lv.length-1:next;
 const D=DIO[kind],dio=D.pic&&lv.length<=D.stones.length?D:null;
 if(!dio&&kind==='math')return false;   // Fraction Bay has no old backdrop path: its list stays
 const pts=dio?dio.stones.slice(0,lv.length):pathPoints('english',lv.length);
 const wrap=el('div','w-stagewrap wisl'+(dio?' wisl--dio':'')),stage=el('div','w-stage');stage.style.backgroundImage='url("'+(dio?dio.pic:ART['bg/english'])+'")';
 const ol=el('ol','w-path');ol.setAttribute('aria-label','השלבים של האי, לפי הסדר');
 let walker=null,timer=0,walk=null,run=0,where=here,clip=null;
 const at=k=>({x:pts[k][0],y:pts[k][1]});
 const mem=id.key&&me.av?id.key+':'+(kind==='math'?'m':'')+i.id:null,was=mem?shownAt(mem):null;   // Fraction Bay's islands apart from English ones (m1 ... m4)
 const size=k=>{if(dio)walker.style.setProperty('--wh',(tall(me.av)*pts[k][2]/FIG).toFixed(2))};
 const put=k=>{where=k;walker.style.left=at(k).x+'%';walker.style.top=at(k).y+'%';size(k)};
 if(me.av){const full=ART['walk/'+me.av];
  walker=el('span','w-walker'+(full?' w-walker--full':'')+(dio&&full?' w-walker--dio':''));walker.setAttribute('aria-hidden','true');
  const im=pic(me.av,'w-walker__pic');if(full){im.src=full;im.addEventListener('error',()=>{walker.classList.remove('w-walker--full','w-walker--dio');im.src=ART['av/'+me.av]},{once:true})}   // its walker file fails: the waist-up still
  walker.appendChild(im);
  put(was!=null&&was<here&&was>=0&&canMove()?was:here)}
 if(mem)keepAt(mem,here);
 /* the walker's resting place: its middle on the stone (the old backdrop), or its feet on it (the diorama) */
 const BY=()=>walker.classList.contains('w-walker--dio')?'-96.9%':'-50%';
 /* walk along the stones (each straight stretch of the dotted line is one hop), seq the stones in order; per ms a hop */
 async function stroll(seq,per){
  const me_=++run,r=stage.getBoundingClientRect(),P=k=>({x:at(k).x*r.width/100,y:at(k).y*r.height/100,s:dio?pts[k][2]:1}),end=P(seq[seq.length-1]),by=BY();
  const T=(p,extra)=>`translate(calc(-50% + ${(p.x-end.x).toFixed(1)}px),calc(${by} + ${(p.y-end.y).toFixed(1)}px))`+(extra||'');
  put(seq[seq.length-1]);walker.classList.add('is-walking');
  for(let j=1;j<seq.length;j++){
   const a=P(seq[j-1]),b=P(seq[j]),mid={x:(a.x+b.x)/2,y:(a.y+b.y)/2-HOP},last=j===seq.length-1,sa=(a.s/end.s).toFixed(3),sb=(b.s/end.s).toFixed(3),sm=((a.s+b.s)/2/end.s).toFixed(3);
   walker.classList.toggle('w-walker--left',b.x<a.x-1);
   walk=walker.animate([{transform:T(a,` scale(${sa})`)},{transform:T(mid,` scale(${(sm*.95).toFixed(3)},${(sm*1.05).toFixed(3)})`),offset:.5},{transform:T(b,last?` scale(${sb})`:` scale(${(sb*1.06).toFixed(3)},${(sb*.94).toFixed(3)})`),offset:.88},{transform:T(b,` scale(${sb})`)}],
    {duration:per,easing:'ease-in-out',fill:'forwards'});
   try{await walk.finished}catch(e){}
   if(me_!==run)return false}
  if(walk)walk.cancel();walk=null;walker.classList.remove('is-walking');return true}
 const steps=(a,b)=>{const d=b>a?1:-1,q=[];for(let k=a;k!==b+d;k+=d)q.push(k);return q};
 const stop=()=>{run++;if(walk)walk.cancel();walk=null;if(clip)clip(false);if(walker)walker.classList.remove('is-walking')};
 /* one leg as its clip, laid over the picture (docs/PATH_WALK.md): only this character's, only this leg, fetched now.
    It plays muted and inline; the character's sprite goes when the clip starts (its first frame is the picture with
    the character on the old stone) and comes back on the new stone when it ends. A tap on it skips to that end. Not
    started within START_MS, or failing: the hop. Leaving the screen tears it down (no download left running). */
 function leg(src,from,to){
  const v=document.createElement('video');v.className='w-clip';v.muted=true;v.defaultMuted=true;v.playsInline=true;v.setAttribute('playsinline','');
  v.preload='auto';v.disablePictureInPicture=true;v.setAttribute('aria-hidden','true');
  /* its layout inline, so it never depends on css/avatar.css (an older one cached for ten minutes after a ship would
     put the clip in the page's flow, review of #205) */
  v.style.cssText='position:absolute;inset:0;z-index:5;width:100%;height:100%;object-fit:cover;border-radius:inherit;opacity:0;pointer-events:none';
  const fade=k=>{for(const e of [ol,stage.querySelector('.w-line')])if(e)e.style.opacity=k?'0':''};
  let on=false,tm=0;
  const gone=()=>{removeEventListener('hashchange',left);ol.removeEventListener('focusin',left);fade(false);try{v.pause();v.removeAttribute('src');v.load()}catch(e){}v.remove();clip=null};
  /* hop: the clip never showed, so the character still stands on the old stone and hops; otherwise it is on the new one */
  clip=hop=>{clearTimeout(tm);gone();walker.style.visibility='';put(to);if(hop&&!on&&live()&&wrap.isConnected){put(from);stroll(steps(from,to),STEP_MS)}};
  const left=()=>{if(clip)clip(false)};
  addEventListener('hashchange',left);
  /* the stones are only faded while it plays (opacity), so the keyboard still reaches them: focusing one ends the clip
     (the path is back), and Enter opens that level at once */
  ol.addEventListener('focusin',left);
  tm=setTimeout(()=>{if(!on&&clip)clip(true)},START_MS);
  v.addEventListener('playing',()=>{if(on||!clip)return;on=true;clearTimeout(tm);walker.style.visibility='hidden';put(to);v.classList.add('is-on');v.style.opacity='1';v.style.pointerEvents='auto';fade(true)},{once:true});
  v.addEventListener('ended',()=>{if(clip)clip(false)});
  v.addEventListener('error',()=>{if(clip)clip(true)});
  v.addEventListener('pointerdown',e=>{if(!on)return;e.preventDefault();e.stopPropagation();if(clip)clip(false)});
  v.src=src;stage.appendChild(v);
  const p=v.play();if(p&&p.catch)p.catch(()=>{if(clip)clip(true)})}
 function open(k){const route=R+i.id+'/'+lv[k].t,busy=!!timer||!!clip||(walker&&walker.classList.contains('is-walking'));clearTimeout(timer);timer=0;
  /* no walk, or a second tap during one (or during the arrival or its clip): it ends there and the level opens at once */
  if(busy||!walker||!canMove()){stop();if(walker)put(k);return go(route)}
  /* along the stones to the tapped one, all of it in WALK_MS; the level opens when it arrives */
  const q=k===where?[k,k]:steps(where,k);stroll(q,WALK_MS/(q.length-1));   // its own stone: a hop on the spot
  timer=setTimeout(()=>{timer=0;if(live())go(route)},WALK_MS)}
 lv.forEach((q,k)=>{
  const state=q.s?'done':k===next?'current':'open',li=el('li');li.style.left=pts[k][0]+'%';li.style.top=pts[k][1]+'%';
  const b=stone(state,'שלב '+(k+1)+': '+q.L.name+', '+STARS_HE[q.s]+(k===next?', כאן אתם עכשיו':''),state==='open'?'current':state);
  b.dataset.to=R+i.id+'/'+q.t;
  b.appendChild(el('span','w-st__mark',String(k+1)));
  if(q.s){const st=el('span','w-st__stars');st.insertAdjacentHTML('beforeend',starRow(q.s));b.appendChild(st)}   // the game's own star row (ui.js), no outside text
  /* the label: the level's name and sub-line exactly as in the list, toward the middle, never off the picture; it is
     inside the button, so stone and label are one target */
  /* on the diorama the stones climb close together, so the labels alternate sides (never two on top of each other) */
  const lab=el('span','w-st__name '+((dio?(dio.sides?dio.sides[k]==='r':k%2===0):pts[k][0]<50)?'w-st__name--r':'w-st__name--l'));
  lab.append(el('b',null,q.L.name),el('small',null,q.L.sub));b.appendChild(lab);
  b.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();open(k)});
  li.appendChild(b);ol.appendChild(li)});
 stage.appendChild(line(pts,here));stage.appendChild(ol);if(walker)stage.appendChild(walker);wrap.appendChild(stage);
 /* a stone picture that fails: back to today's list (the stones are buttons over a picture that is not there) */
 let back=false;const undo=()=>{if(back||!wrap.isConnected)return;back=true;stop();wrap.replaceWith(list);list.style.visibility='';sec.classList.remove('wpath');if(hint)hint.remove()};   // a glide already under way still opens its level
 for(const im of ol.querySelectorAll('img'))im.addEventListener('error',undo,{once:true});
 /* Pitzi's hint from the list screen (the same words), one line under the path */
 const g=sec.querySelector('.guide .label'),hint=g&&g.textContent.trim()?el('p','w-hint',g.textContent.trim()):null;
 list.replaceWith(wrap);if(hint)wrap.after(hint);sec.classList.add('wpath');
 /* a label that would cross the screen's edge (the diorama's stones sit further right) wraps narrower instead */
 if(dio)for(const n of ol.querySelectorAll('.w-st__name')){const r=n.getBoundingClientRect(),W=document.documentElement.clientWidth;
  if(r.right>W-4)n.style.maxInlineSize=Math.max(96,W-4-r.left)+'px';else if(r.left<4)n.style.maxInlineSize=Math.max(96,r.right-4)+'px'}
 /* arriving after a level: from the stone shown last time to the current one, once the path is on the screen (a
    moment, so the child sees where it starts). One stone on, with this character's clip for that leg: the clip;
    otherwise one hop per stone */
 const film=walker&&dio&&where===here-1&&walker.classList.contains('w-walker--dio')?CLIPS[kind+'-'+me.av+'-'+(where+1)+(here+1)]:null;
 if(walker&&where!==here)setTimeout(()=>{if(!live()||!walker.isConnected||where===here||timer)return;
  if(film&&canMove()&&!lean())leg(film,where,here);else stroll(steps(where,here),STEP_MS)},350);
 window.__world={...(window.__world||{}),path:{kind,island:i.id,levels:lv.map(q=>q.t),here,next,walker:!!walker,from:where,key:id.key,dio:!!dio,film}};   // for the tests
 return true}
