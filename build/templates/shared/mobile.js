/* Phone navigation shared by the three explorers (injected by build/build.py). */
(()=>{
const mq=matchMedia("(max-width:760px)");
const fbar=document.getElementById("fbar"),det=document.getElementById("det"),tabs=document.querySelector(".viewsw");
if(!fbar||!det)return;
const home={tabs:tabs&&[tabs.parentNode,tabs.nextSibling],fbar:[fbar.parentNode,fbar.nextSibling]};
const mbar=document.createElement("div");mbar.className="mbar";mbar.id="mbar";
const grid=fbar.querySelector(".fgrid");const search=grid&&grid.querySelector(".fld");
const fb=document.createElement("button");fb.type="button";fb.className="mfilt";fb.setAttribute("aria-expanded","false");fb.setAttribute("aria-controls","fbar");
if(search)search.after(fb);
fb.addEventListener("click",()=>{const o=!fbar.classList.contains("fopen");fbar.classList.toggle("fopen",o);fb.setAttribute("aria-expanded",String(o))});
function count(){const n=[...grid.querySelectorAll("select")].filter(s=>s.selectedIndex>0&&s.value!=="All").length;fb.innerHTML=`Filters${n?` <b>${n}</b>`:""}`}
document.addEventListener("change",count);document.addEventListener("click",()=>setTimeout(count,0));count();
/* full-screen detail sheet */
const bar=document.createElement("div");bar.className="sheetbar";bar.innerHTML='<button type="button" aria-label="Back to the list"><svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d="M11 3L5 9l6 6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>Back</button><span></span>';
document.body.appendChild(bar);
let pushed=false,before=location.href;
const selected=()=>window.__arch?!!window.__arch.S.sel:window.__uc?!!window.__uc.S.sel:window.__refmap?!!window.__refmap.state().sel:false;
function title(){const h=det.querySelector("h2,h3");bar.querySelector("span").textContent=h?h.textContent:""}
function open(push){if(!mq.matches||!selected())return;if(!document.body.classList.contains("sheet")){document.body.classList.add("sheet");if(push){const now=location.href;if(before!==now)history.replaceState(history.state,"",before);history.pushState(null,"",now);pushed=true}}det.scrollTop=0;title()}
function close(fromPop){if(!document.body.classList.contains("sheet"))return;document.body.classList.remove("sheet");if(pushed&&!fromPop){pushed=false;history.back()}else pushed=false}
bar.querySelector("button").addEventListener("click",()=>close(false));
addEventListener("popstate",()=>close(true));
addEventListener("keydown",e=>{if(e.key==="Escape")close(false)});
new MutationObserver(()=>{if(document.body.classList.contains("sheet")){title();det.scrollTop=0}}).observe(det,{childList:true});
document.addEventListener("click",e=>{
  if(!mq.matches)return;
  if(e.target.closest(".det .x")){close(false);return}
  const t=e.target.closest("#map .cc,#map .card,[data-uc],[data-go],[data-doc]");
  if(!t||t.closest("#mbar"))return;
  if(!document.body.classList.contains("sheet"))before=location.href;
  if(t.closest("#det")){setTimeout(title,0);return}
  setTimeout(()=>open(true),0)},true); /* capture: the pages re-render the clicked card */
/* a short intro on phones, expandable */
const lede=document.querySelector(".hd .lede,.lede");
if(lede){const mb=document.createElement("button");mb.type="button";mb.className="mmore";mb.textContent="More about this explorer";lede.after(mb);lede.classList.add("mclamp");
  mb.addEventListener("click",()=>{const c=lede.classList.toggle("mclamp");mb.textContent=c?"More about this explorer":"Less"})}
/* move chrome into the sticky bar on phones, back on wider screens */
function layout(){
  if(mq.matches){
    if(!mbar.isConnected){fbar.parentNode.insertBefore(mbar,fbar);if(tabs)mbar.appendChild(tabs);mbar.appendChild(fbar)}
    const lg=document.querySelector("details.lg");if(lg&&!lg.dataset.m){lg.open=false;lg.dataset.m="1"}
  }else if(mbar.isConnected){
    if(tabs)home.tabs[0].insertBefore(tabs,home.tabs[1]);home.fbar[0].insertBefore(fbar,home.fbar[1]);mbar.remove();close(true);fbar.classList.remove("fopen")}
}
mq.addEventListener("change",layout);layout();
/* a deep link to one item opens it straight away */
if(mq.matches&&/(^#|[#&])(c|uc|doc)=/.test(location.hash))setTimeout(()=>open(false),60);
addEventListener("hashchange",()=>{if(mq.matches&&/(^#|[#&])(c|uc|doc)=/.test(location.hash))setTimeout(()=>open(false),30);else if(!selected())close(true)});
})();
