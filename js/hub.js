/* The home hub, take 4 (the owner's pick of 29.11: docs/mock/hub2.html, the designer's notes in PR #179): the pupil's
   character fills the screen, and what can be played is laid over it: the status strip, today's focus, four slanted
   subjects in one row standing on the bar (Science, English, Fraction Bay, Language; the outer two smaller and locked,
   "בקרוב"; docs/mock/hub8.html), the round "ממשיכים" above them, and a bar of slanted tiles. The side column (the mock exam, Beach Run) is off for now (SIDE below). Behind two flags: the new look (?ds=1, js/dsflag.js) and the hub (?hub=1, js/main.js hubOn).
   main.js loads this file only when both are on; with either off nothing of it is fetched.

   It draws only: every button leads to a screen the game already has, through main.js's go() (or run.html for Beach
   Run), so nothing that is reachable today stops being reachable. It stores nothing and makes no request but its own
   pictures. The character, the level, the energy and today's focus come from js/avatar.js, read through its
   namespace: a phone that still holds an older avatar.js (without hubInfo) shows Pitzi and the stars only
   (tests/cache_mix.py). */
import {toast} from './ui.js';
const A='assets/al/';
/* the owner (29.11, evening): the side column with the mock exam and Beach Run is off for now; true brings it back. Their
   screens and addresses stay (#mock, run.html) */
const SIDE=false;
/* the subjects still to come: a locked banner each, a tap says so and goes nowhere */
const SOON_LINE='בקרוב! עוד מעט נפתח כאן אי חדש';
const SEA=A+'bg/sea.hf_20261124_210013_f6e9010a-f742-47cc-a849-a034fbb86389.webp';
const PIC={en:A+'map/island-english.hf_20261124_204630_98804c09-ff9f-4866-a58b-74965b1b6486.webp',
 math:A+'map/island-math.hf_20261124_204628_e048bc28-1511-4e08-9368-35d100bbc03d.webp',
 run:A+'pitzi/walk.hf_20261124_204533_6b05352f-cf3d-487b-b4dd-8f493652b3dd.webp',
 mock:A+'ui/star.hf_20261124_204752_16b19e69-f69a-402a-afa5-c5d057da9e7b.webp',
 pitzi:A+'pitzi/wave.hf_20261124_204450_c2effc24-9597-44ee-9eb7-204c981203c3.webp',
 bolt:A+'ui/bolt.hf_20261124_204753_81064ec7-491c-4adf-a877-ca6732370d26.webp',
 star:A+'ui/star.hf_20261124_204752_16b19e69-f69a-402a-afa5-c5d057da9e7b.webp'};
/* the full-height hero art (1080 wide poster and a 4.5 s seamless loop), for ten characters so far; the others show
   their 256 px still (avatar.js) as large as it holds */
const H=A+'hero/';
export const HERO={
 'girl-braids':['girl-braids.hf_20261129_110430_21186e33-9231-469c-8384-32694b827026.webp','girl-braids-loop.hf_20261129_111912_b5a0bcdb-48e7-4f12-8682-3fdf6a9ab0e1.mp4'],
 'boy-cap':['boy-cap.hf_20261129_110430_f3882256-a565-4854-9b96-8b3859498d0c.webp','boy-cap-loop.hf_20261129_110713_4351b937-b882-474b-adda-8e5aa61c0374.mp4'],
 'girl-ponytail':['girl-ponytail.hf_20261129_111347_4d839c9e-b805-4648-a4d7-abde36be1cb8.webp','girl-ponytail-loop.hf_20261129_111915_8fdfae43-ed2a-4dd2-bed1-70e5460eb91a.mp4'],
 'girl-curls':['girl-curls.hf_20261129_111349_c286ab3c-31c4-4fe7-891e-c20724aba37e.webp','girl-curls-loop.hf_20261129_111820_fa5989d3-3b49-45f4-887f-899d598cba9c.mp4'],
 'girl-glasses':['girl-glasses.hf_20261129_111352_d4ff352f-006e-4fcc-83a2-99b144a7e0c2.webp','girl-glasses-loop.hf_20261129_111755_4c671a25-0eef-4794-9709-2429387e9ab7.mp4'],
 'boy-blond':['boy-blond.hf_20261129_111349_2bcbdbf3-08b6-4d32-a94a-c8eb0e5c86bf.webp','boy-blond-loop.hf_20261129_111756_272237bd-a61a-4278-b89c-b537ee311977.mp4'],
 'boy-scarf':['boy-scarf.hf_20261129_111349_eb5b3b2c-b1ec-40da-b46c-9a449230206b.webp','boy-scarf-loop.hf_20261129_111758_9dcc4ab6-84e1-4e33-aa99-936ad08e75e7.mp4'],
 'boy-curls':['boy-curls.hf_20261129_111349_fcc6ea86-3b69-4199-ae50-e7a1c3b3c07c.webp','boy-curls-loop.hf_20261129_112256_4a9bef4c-729b-45b5-8bd1-41171345f47c.mp4'],
 fox:['fox.hf_20261129_111348_bed02153-8225-47f7-a35d-ce68728be89d.webp','fox-loop.hf_20261129_111759_8af8256f-ab29-4330-a89c-fb05174ab6db.mp4'],
 cat:['cat.hf_20261129_111347_3a9b3543-653b-4579-b982-61cba265cb34.webp','cat-loop.hf_20261129_115134_e7e83ce8-d334-4530-b8c0-b2b27a237872.mp4']};

const el=(t,c,txt)=>{const e=document.createElement(t);if(c)e.className=c;if(txt!=null)e.textContent=txt;return e};
const ltr=v=>{const b=el('bdi');b.dir='ltr';b.textContent=String(v);return b};   // a number inside Hebrew text
const img=(src,c,alt='')=>{const i=el('img',c);i.src=src;i.alt=alt;i.decoding='async';i.draggable=false;return i};
function css(){if(document.querySelector('link[href="css/hub.css"]'))return;const l=document.createElement('link');l.rel='stylesheet';l.href='css/hub.css';document.head.appendChild(l)}

/* draws the hub into view. c (from main.js): go(route), live(), stars, max, cont {to, he} | null, en ("12/66": the
   English stars), mock (its small line), board (a signed-in pupil: the class board exists). Plain text only: numbers
   are put in their own left-to-right runs here */
/* the hub's own art (the designer's, #182; assets/al/sources.tsv): the two banners and the bar's tiles */
const HA=A+'hub/',TJ='.hf_20261129_144911_a6b441a1-c89c-4bd7-a203-3db9d6d1c07b.webp';
const ART4={en:HA+'ban-en.hf_20261129_145613_57e6aa44-3917-4277-ba44-88ece6208bbb.webp',math:HA+'ban-math.hf_20261129_145612_b3a91a72-7e71-47fa-88a8-f7487669be24.webp',
 sci:HA+'ban-science.hf_20261129_215633_0870adce-6f57-4f37-9003-ed24d2a2fdaa.webp',lang:HA+'ban-language.hf_20261129_215632_e997badf-a3c9-4cf3-b847-14349ae3c1e4.webp',
 board:HA+'tab-board'+TJ,chars:HA+'tab-characters'+TJ,coll:HA+'tab-collection'+TJ,home:HA+'tab-home'+TJ,set:HA+'tab-settings'+TJ};
/* the two faded figures beside the hero: other characters, never the pupil's own */
const GHOSTS=['fox','boy-blond','girl-curls','cat'];

/* draws the hub into view. c (from main.js): go(route), live(), stars, max, cont {to, he} | null, en ("12/66": the
   English stars), mock (its small line), board (a signed-in pupil: the class board exists), who {n, pts} (the Sheet's
   class: the name and the points, as the subjects screen says them). Plain text only: numbers are put in their own
   left-to-right runs here */
export async function draw(view,c){
 off();css();
 const sec=el('section','scr hub');sec.dataset.hub='1';sec.setAttribute('aria-label','מסך הבית');
 const fig=el('div','hub__fig');sec.appendChild(fig);
 const ghosts=el('div','hub__ghosts');ghosts.setAttribute('aria-hidden','true');sec.appendChild(ghosts);
 const streak=el('div','hub__streak');streak.setAttribute('aria-hidden','true');sec.appendChild(streak);
 sec.appendChild(el('div','hub__shade'));

 const top=el('div','hub__top');sec.appendChild(top);   // js/main.js whoChip puts the "who is playing" pill in here
 const strip=el('div','hub__strip');top.appendChild(strip);
 const lvl=el('span','hub__lvl');const en=el('span','hub__en');en.appendChild(img(PIC.bolt,'hub__ico'));const bar=el('span','hub__bar'),fill=el('i');bar.appendChild(fill);en.appendChild(bar);
 const st=el('span','hub__chip');st.appendChild(img(PIC.star,'hub__ico'));const sb=el('b');sb.appendChild(ltr(c.stars));st.appendChild(sb);st.setAttribute('aria-label',`${c.stars} כוכבים`);
 strip.append(lvl,en,st);lvl.hidden=en.hidden=true;   // shown once avatar.js has answered
 /* the Sheet's class: who is signed in and the points, as the subjects screen says it (the new backend has its pill) */
 if(c.who){const w=el('p','hub__who');w.appendChild(el('span',null,c.who.n));w.appendChild(document.createTextNode(' · '));w.appendChild(ltr(c.who.pts));w.appendChild(document.createTextNode(' נקודות'));top.appendChild(w)}
 const card=el('div','hub__cardrow');top.appendChild(card);   // today's focus, or the invitation to choose a character

 const btn=(cls,to,label)=>{const b=el('button',cls);b.type='button';b.dataset.hubTo=to;if(label)b.setAttribute('aria-label',label);return b};
 const ol=t=>el('span','hub__ol',t);   // the outlined lettering of the mock

 /* the side column: the mock exam, Beach Run (off for now, SIDE) */
 if(SIDE){const side=el('div','hub__side');
  const sm=btn('hub__sd hub__sd--mock','mock');sm.append(img(PIC.mock,'hub__sdi'),ol('מבחן דמו'));if(c.mock)sm.appendChild(el('small','hub__sds',c.mock));
  const sr=btn('hub__sd hub__sd--run','run');sr.append(img(PIC.pitzi,'hub__sdi'),ol('ריצת החוף'));
  side.append(sm,sr);sec.appendChild(side)}

 /* the four subjects in one row, from the right: Science, English, Fraction Bay, Language (the outer two smaller); the
    round "ממשיכים" above them. A locked one is a button named "{subject} · בקרוב", aria-disabled: a tap says SOON_LINE and goes nowhere */
 const fan=el('div','hub__fan');   // one row standing on the tab bar (the owner's pick, 30.11: docs/mock/hub8.html, "מחוברת לסרגל")
 const bE=btn('hub__ban hub__ban--en'+(c.cont?' hub__ban--cur':''),'map');bE.append(img(ART4.en,'hub__art'),el('span','hub__pr'),ol('אנגלית'));bE.querySelector('.hub__pr').appendChild(ltr(c.en));
 const bM=btn('hub__ban hub__ban--math','math');bM.append(img(ART4.math,'hub__art'),el('span','hub__pr','שברים'),ol('חשבון'));
 const soon=(k,he)=>{const b=el('button','hub__ban hub__ban--soon hub__ban--'+k);b.type='button';b.dataset.hubSoon=k;b.setAttribute('aria-disabled','true');b.setAttribute('aria-label',he+' · בקרוב');
  if(ART4[k])b.appendChild(img(ART4[k],'hub__art'));b.append(el('span','hub__soon','בקרוב'),ol(he));return b};
 fan.append(soon('sci','מדעים'),bE,bM,soon('lang','שפה'));sec.appendChild(fan);   // from the right: Science, English, Fraction Bay, Language
 const goB=btn('hub__go',c.cont?c.cont.to:'map','ממשיכים · '+(c.cont?c.cont.he:'אנגלית'));goB.append(el('i',null,'▶'),el('span',null,'ממשיכים'));sec.appendChild(goB);

 /* the bar, from the right: לוח (only a signed-in pupil has a class board), דמויות, בית (here, gold), אוסף, הגדרות */
 const nav=el('nav','hub__tabs');nav.setAttribute('aria-label','תפריט');
 const tab=(to,pic,he,home)=>{const b=home?el('span','hub__tab hub__tab--home'):btn('hub__tab',to);if(home)b.setAttribute('aria-current','page');
  b.append(img(pic,'hub__ti'),ol(he));nav.appendChild(b);return b};
 if(c.board)tab('board',ART4.board,'לוח');const tc=tab('avatar',ART4.chars,'דמויות');tab('',ART4.home,'בית',true);tab('collection',ART4.coll,'אוסף');tab('settings',ART4.set,'הגדרות');
 sec.appendChild(nav);

 /* the tapped piece "opens" (a little larger and brighter for 120 ms) before the move, so the tap is felt
    (docs/UI_AUDIT.md); at once with reduced motion or calm mode. One tap only: a second one in those 120 ms is ignored */
 let opening=false;
 sec.addEventListener('click',e=>{const s=e.target.closest('[data-hub-soon]');if(s&&sec.contains(s)){toast(SOON_LINE,2600);s.classList.remove('hub--shake');void s.offsetWidth;s.classList.add('hub--shake');return}
  const b=e.target.closest('[data-hub-to]');if(!b||!sec.contains(b)||opening)return;const to=b.dataset.hubTo;
  const go=()=>{if(to==='run'){location.href='run.html';return}c.go(to)};
  if(still()==='motion'||still()==='calm')return go();
  opening=true;b.classList.add('hub--tap');setTimeout(()=>{opening=false;if(sec.isConnected)go()},120)});
 /* the column and the card sit under the top, whatever it holds (the pill, the Sheet's line): its height as --hub-top */
 const fit=()=>{if(sec.isConnected)sec.style.setProperty('--hub-top',Math.round(top.getBoundingClientRect().height)+'px')};
 try{new ResizeObserver(fit).observe(top)}catch(e){}
 view.replaceChildren(sec);fit();

 /* who is playing: the character, the level, the energy and today's focus (js/avatar.js), when this avatar.js has them */
 let info=null;try{const m=await import('./avatar.js');if(typeof m.hubInfo==='function')info=await m.hubInfo()}catch(e){}
 if(!c.live()||!sec.isConnected)return;
 if(info){lvl.replaceChildren('רמה ',ltr(info.level));fill.style.inlineSize=Math.round(100*info.frac)+'%';en.setAttribute('aria-label',`אנרגיה: ${Math.round(100*info.frac)}% עד הרמה הבאה`);lvl.hidden=en.hidden=false}
 hero(fig,info,ghosts);
 if(info&&info.av){const s=info.art&&info.art.replace('/al/av/','/al/avhero/');if(s){const f=img(s,'hub__ti hub__ti--face');f.addEventListener('error',()=>{if(f.src.includes('/al/avhero/'))f.src=info.art},{once:true});tc.querySelector('.hub__ti').replaceWith(f)}}
 /* no character yet: the card invites a choice (the designer, 29.11: nobody is kept from learning, "ממשיכים" stays);
    otherwise today's focus (the map's "המיקוד להיום"), when there is one */
 if(info&&info.key&&!info.av){const k=btn('hub__card hub__card--pick','avatar');k.append(el('span','hub__tag','חדש'),img(PIC.pitzi,'hub__ci'),el('b',null,'✦ בוחרים דמות'));card.appendChild(k)}
 else if(info&&info.focus&&info.focus.island){const F=info.focus,k=btn('hub__card','island/'+F.island,`המיקוד להיום: ${F.count} מילים לחזק`);
  const t=el('span','hub__ct');t.append(el('b',null,'המיקוד להיום'));const s2=el('small');s2.append(ltr(F.count),document.createTextNode(' מילים לחזק'));t.appendChild(s2);
  k.append(el('span','hub__tag','היום'),img(PIC.en,'hub__ci'),t);card.appendChild(k)}
 fit();
 /* with ?learn=1 (js/review.js, loaded only then and not waited for): the daily review's card takes the focus card's place
    once it answers, when there are questions today or today's review is done; with too little to review the focus card
    stays. The number of questions is in the card's text, never a badge */
 let L=false;try{L=localStorage.getItem('wi_learn')==='1'}catch(e){}
 if(L&&!card.querySelector('.hub__card--pick'))import('./review.js').then(m=>{const rv=typeof m.card==='function'?m.card():null;
  if(!rv||!(rv.n>0||rv.done)||!c.live()||!sec.isConnected||card.querySelector('.hub__card--pick'))return;
  const on=rv.n>0,k=on?btn('hub__card hub__card--rv','review',`החזרה של היום: ${rv.n} שאלות, 5 דקות`):el('div','hub__card hub__card--rv hub__card--none');
  const t=el('span','hub__ct'),s2=el('small');t.append(el('b',null,on?'החזרה של היום':'אין חזרה היום'));
  if(on)s2.append(ltr(rv.n),document.createTextNode(' שאלות · 5 דקות'));else s2.textContent='הכול זכור! אפשר לשחק חופשי';t.appendChild(s2);
  k.append(el('span','hub__tag','היום'),el('span','hub__ri',on?'↻':'✓'),t);card.replaceChildren(k);fit()}).catch(()=>{});
 /* this week's words: a released level (js/content.js), behind the content switch (c.content), on its own row under today's card;
    its title as text only, never in an attribute (docs/CONTENT_FORMAT.md): the card is named by its own text */
 if(c.content===true)import('./content.js').then(C=>C.thisWeek()).then(w=>{if(!w||!c.live()||!sec.isConnected)return;
  const row=el('div','hub__cardrow hub__cardrow--week'),k=btn('hub__card hub__card--week','cplay/'+w.id),t=el('span','hub__ct');
  t.append(el('b',null,'המילים של השבוע'),el('small',null,w.title));k.append(el('span','hub__tag','השבוע'),img(PIC.en,'hub__ci'),t);row.appendChild(k);top.appendChild(row);fit()}).catch(()=>{});
 if(fig.dataset.loop)later(fig,sec);
}

/* the backdrop: the hero poster over the whole screen (its loop comes later), else the character's still in a glow,
   else Pitzi; beside a hero, two other characters, faded */
function hero(fig,info,ghosts){fig.replaceChildren();ghosts.replaceChildren();
 const av=info&&info.av,h=av&&Object.hasOwn(HERO,av)&&HERO[av];
 if(h){fig.className='hub__fig hub__fig--hero';fig.appendChild(img(H+h[0],'hub__hero','הדמות שלי'));fig.dataset.loop=H+h[1];
  /* the two faded figures are decoration (about 200 KB each): only once the page is idle, and not on data saver or a
     slow connection */
  const add=()=>{if(!ghosts.isConnected||still()==='data'||ghosts.childElementCount)return;
   GHOSTS.filter(g=>g!==av).slice(0,2).forEach((g,k)=>ghosts.appendChild(img(H+HERO[g][0],'hub__ghost hub__ghost--'+(k?'b':'a'))))};
  if(typeof requestIdleCallback==='function')requestIdleCallback(add,{timeout:3000});else setTimeout(add,1200);return}
 /* the 640 px still (assets/al/avhero/, the same name as the 256 px one in assets/al/av/); the small one if it is missing */
 if(av&&info.art){fig.className='hub__fig hub__fig--still';const i=img(info.art.replace('/al/av/','/al/avhero/'),'hub__still','הדמות שלי');
  i.addEventListener('error',()=>{if(i.src.includes('/al/avhero/'))i.src=info.art},{once:true});fig.style.backgroundImage=`url(${SEA})`;fig.appendChild(i);return}
 fig.className='hub__fig hub__fig--pitzi';fig.style.backgroundImage=`url(${SEA})`;fig.appendChild(img(PIC.pitzi,'hub__pz','פיצי'))}

/* the hero's clip (4.5 s, muted, about 3 MB): only after the hub is drawn and the page is idle, and never with reduced
   motion, the game's calm mode, data saver or a connection the browser reports as slow; those keep the poster. It plays
   ONCE when the hub is entered (an endless loop was tiring: the owner, 29.11), then fades back to the poster (its last
   frame is often mid-motion: the owner, 30.11); a tap on the character plays it once more. It goes over the poster only once it plays, and pauses while the tab is hidden */
export function still(){
 try{if(matchMedia('(prefers-reduced-motion: reduce)').matches)return'motion'}catch(e){}
 if(document.documentElement.classList.contains('calm'))return'calm';
 const n=navigator.connection;if(n&&(n.saveData||/(^|-)2g$|^3g$/.test(n.effectiveType||'')))return'data';
 return''}
/* the hub's loop is ended (paused, its source dropped so the download stops and the player is freed, its listener
   removed) when the hub is left: another address (a tile, the back button), or the hub drawn again. Review of #178 */
let off=()=>{};
/* main.js route() calls this on every screen change, so a loop never outlives its hub, even when the screen is
   replaced with no change of address (review of #178) */
export function leave(){off()}
function later(fig,sec){if(still())return;
 let v=null,vis=null,was=false,dead=false;
 /* ended for good (the hub left, or a clip that cannot play): nothing starts again from this hub, so a tap never makes a
    player or a listener that nothing would tear down, nor fetches the 3 MB again (review of #188) */
 const end=()=>{dead=true;removeEventListener('hashchange',end);if(vis)document.removeEventListener('visibilitychange',vis);vis=null;
  if(v){try{v.pause();v.removeAttribute('src');v.load()}catch(e){}v.remove();v=null}off=()=>{}};
 off=end;addEventListener('hashchange',end);
 const poster=fig.querySelector('.hub__hero');
 const start=()=>{if(dead||!sec.isConnected||still()||fig.querySelector('.hub__loop'))return;
  v=el('video','hub__loop');v.muted=true;v.defaultMuted=true;v.loop=false;v.playsInline=true;v.preload='auto';v.disablePictureInPicture=true;
  v.setAttribute('muted','');v.setAttribute('playsinline','');v.setAttribute('aria-hidden','true');v.tabIndex=-1;
  /* shown while it plays (each time), faded back to the poster when it ends (css/hub.css: 300 ms) */
  const me=v;me.addEventListener('playing',()=>{if(!sec.isConnected)return end();me.classList.add('on')});
  me.addEventListener('ended',()=>me.classList.remove('on'));
  me.addEventListener('error',end,{once:true});   // a loop that cannot play: the poster stays
  v.src=fig.dataset.loop;fig.appendChild(v);
  /* hidden: paused; back in front: on again only if it was playing (a clip that ended stays ended, the poster showing) */
  vis=()=>{if(!v)return;if(!sec.isConnected)return end();if(document.hidden){was=!v.paused&&!v.ended;v.pause()}else if(was){was=false;v.play().catch(()=>{})}};
  document.addEventListener('visibilitychange',vis);
  if(!document.hidden)v.play().catch(()=>{})};
 /* a tap on the character: once more (from the start), or the first time if the page has not been idle yet */
 const again=el('button','hub__again');again.type='button';again.setAttribute('aria-label','הדמות שלי: עוד פעם');sec.appendChild(again);
 again.addEventListener('click',()=>{if(dead||still()||!sec.isConnected)return;if(!v)return start();try{v.currentTime=0}catch(e){}if(!document.hidden)v.play().catch(()=>{})});
 const idle=()=>{if(typeof requestIdleCallback==='function')requestIdleCallback(start,{timeout:3000});else setTimeout(start,1200)};
 if(poster&&!poster.complete)poster.addEventListener('load',idle,{once:true});else idle()}
