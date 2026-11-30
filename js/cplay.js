/* A released level (js/content.js, docs/CONTENT_ENGINE.md phase 0), behind the content switch (SET.content). A module
   of its own, fetched only on the #cplay route, so the map's first load does not carry it (tests/weight.py).
   Phase 0: the slingshot with the level's words. Answers go into the history under w:<en> like a unit's words (the
   daily review picks them up); the level's stars are shown, not kept (no island owns them yet). The level's own text
   (its title, its words) only ever as text.
   x (from js/main.js): live() (still this screen), go(to), loader(), setV(v), setLevel(l) */
import {ISLANDS} from './data.js';
import {hush,esc} from './state.js';
import {SND} from './audio.js';
import {view,stage,setBg,ico,spr,btn,num,confetti,clearFx,hudReset} from './ui.js';
import * as UI from './ui.js';
import * as sling from './sling.js';
import * as C from './content.js';

export async function cplay(id,x){x.loader();
 if(document.documentElement.classList.contains('ds')&&!document.querySelector('link[href="css/ds-levels.css"]')){const k=document.createElement('link');k.rel='stylesheet';k.href='css/ds-levels.css';document.head.appendChild(k)}   // the levels at night, as js/main.js does for an island's levels
 let L=null;
 try{const m=(await C.released()).find(r=>r.id===id);L=m&&await C.level(m)}catch(e){}
 if(!x.live())return;if(!L||!C.playable(L))return x.go('');
 x.setV({name:'play'});stage.dataset.scr='play';setBg('sling1','bottom');hudReset();   // a level like any other: the levels' look (css/ds-levels.css) and fit
 let l=null;
 l=await sling.start(view,{island:ISLANDS[0],type:'sling',words:C.words(L)},{done:r=>{if(l){l.destroy();x.setLevel(null);l=null}result(L,r,x)}});
 if(!x.live()){l.destroy();return}x.setLevel(l)}

function result(L,r,x){clearFx();hush();x.setV({name:'result'});stage.dataset.scr='result';setBg('sling1','bottom');
 view.innerHTML=`<section class="scr result"><div class="scrollp card">
   <h2 class="ribbon"><span></span></h2>
   <div class="bigstars" dir="ltr">${[0,1,2].map(n=>`<span class="bs ${n<r.stars?'on':''}" style="--i:${n}">${spr(n<r.stars?'star':'star_off','')}</span>`).join('')}</div>
   ${spr(r.stars===3?'crab_star':r.stars===2?'crab_happy':'crab_wave','rcrab bob')}
   <p class="line">${num(r.first)} מתוך ${num(r.total)} בניסיון הראשון</p>
   <div class="rbtns">${btn('nav',ico('retry')+' שוב','green xl',`data-to="cplay/${esc(L.id)}" data-force="1"`)}
    <div class="row">${btn('nav','לבית','cream sm','data-to=""')}</div></div>
  </div></section>`;
 view.querySelector('.ribbon span').textContent=L.title;   // the level's own words: as text only
 if(r.stars>=2){confetti();SND.win()}
 [0,1,2].forEach(n=>{if(n<r.stars)setTimeout(()=>SND.star(n),350+n*330)});
 if(typeof UI.heroOnResult==='function')UI.heroOnResult(view,x.live)}
