// Directed learning suggestions, independent of the book's chapter order.
const prior=activeBook.prior||[
 [],[0],[1],[2],[2],[4],[5],[4],[4],[8],[4],[10],[4],[11],
 [11],[11],[14,15],[14],[15],[15],[18],[9],[18,21],
 [2,11],[23,18],[23,1],[23],[4,14],[27],[26,27],[23,29,12],[26,27],[26],[28,29,30],[28,30],[27],
 [6,29],[36,21],[36,30],[30,38],[23,25],[40],[26,12],[40,32],
 [21],[44],[45],[4,27],[47,26],[47],[26,47],[23,26],[4],[52],[53,47],[7],[55,25],[23],[23,56],[18,56],[42,30],[23],
 [47,23],[62,42,48],[63],[63,24]]
const after=i=>prior.flatMap((p,j)=>p.includes(i)?[j]:[])
const chapterAt=p=>chapters.findLast(c=>c.pdf_page<=p)
const pageEntries=entries.slice().sort((a,b)=>a.pdf_page-b.pdf_page)
const entryAt=p=>pageEntries.findLast(e=>e.pdf_page<=p&&owner(e)>=0)
const pageTopic=p=>isPrimer&&p===312?30:Math.max(0,owner(entryAt(p)))
const sampleFor=i=>isPrimer&&[6,8,11,5,7,10,0,1,2,3,4,9,12,13,14].find(k=>library[k][0]===i||conceptLinks[k].includes(i))
const topicName=i=>topics[i]?.title||'未分类'
const recordTopics=r=>unique([r.i,...(conceptLinks[r.k]||[])].filter(i=>topics[i]))
function referenceList(i,r){
 const keys=r?[r.k]:library.flatMap((l,j)=>l[0]===i?[j]:[])
 return unique([r?.ref,...topics[i]?.refs.slice(0,1)||[],...keys.flatMap(k=>sources[k]||[]),...topics[i]?.refs||[],...(topics[i]?.also||[]).map(id=>topics.find(t=>t.id===id)?.refs[0])].filter(n=>byNum[n]))
}
const readingOrder=activeBook.meta.relation==='阅读顺序'
const beforeLabel=readingOrder?'上一主题':'前置知识', afterLabel=readingOrder?'下一主题':'后续学习'
let personal=false,zoomLevel=1,offset=[0,0],dragState=null
function mini(i){
 const before=prior[i],next=after(i)
 const points=[[i,50,50]],lines=[]
 for(const [side,group] of [[0,before],[1,next]]){
  group.slice(0,3).forEach((j,k)=>{
   const n=Math.min(group.length,3),y=50+(k-(n-1)/2)*(n===2?55:35),x=side?83:17
   points.push([j,x,y]);lines.push('<line x1="50%" y1="50%" x2="'+x+'%" y2="'+y+'%"/>')
  })
 }
 return '<div class="mini"><svg>'+lines.join('')+'</svg>'+points.map(([j,x,y])=>'<button data-a="topic" data-id="'+j+'" class="pin '+(j===i?'core':'')+'" style="left:'+x+'%;top:'+y+'%"><b></b><span>'+esc(topicName(j))+'</span></button>').join('')+'</div>'
}
function graphHTML(){
 return '<section id="graph"><div class="bar graphbar"><div class="switch">'+B('local',readingOrder?'阅读顺序':'知识关系','',personal?'':'on')+B('personal','我的地图','',personal?'on':'')+'</div>'+B('info',icon('sidebar')+' 详情')+'</div><div id="plane"></div><div class="zoom">'+I('out','minus','缩小')+B('fit','100%','','percent')+I('in','plus','放大')+'</div></section>'
}
// —— 地图布局：连线插进节点最里面的圆，白色光条缓慢流过，抵达后目标节点扩散淡蓝球壳 ——
const R=6
const gPrev=new Map()
let gLive=new Map()
let gAnim=0
function cut(A,B,r=R){
 const dx=B[0]-A[0],dy=B[1]-A[1],d=Math.hypot(dx,dy)||1,k=Math.min(r,d/2)
 return [A[0]+dx/d*k,A[1]+dy/d*k,B[0]-dx/d*k,B[1]-dy/d*k]
}
function drawGraph(reset=true,animate=true){
 const plane=$('#plane')
 if(!plane)return
 if(reset){zoomLevel=1;offset=[0,0]}
 const w=plane.clientWidth,h=plane.clientHeight,i=focusId
 const stamp=w+'x'+h+'|'+i+'|'+personal
 if(!reset&&plane.dataset.stamp===stamp)return
 plane.dataset.stamp=stamp
 const weak=practice.issues()
 const narrow=w<620&&h>395,coords=new Map(),edges=[],notes=[],active=unique([...trails.flatMap(t=>t.visited),...notebook.indices(),...practice.visited(),...historyList.filter(r=>!r.removed&&topics[r.i]).map(r=>r.i)]).filter(j=>topics[j])
 const graphRoot=$('#graph')
 if(graphRoot){
  graphRoot.querySelector('.masteryBar')?.remove()
  if(personal&&typeof mastery!=='undefined')graphRoot.insertAdjacentHTML('beforeend',mastery.mapBanner())
 }
 if(personal){
  if(!active.length){plane.innerHTML='<div class="empty">'+icon('network')+'<h2>从一个问题开始</h2><p>探索过的知识与已归档的提问会出现在这里。</p>'+B('explore','开始探索','','primary')+'</div>';return}
  active.forEach((j,k)=>{
   const a=k*2.4,r=Math.sqrt(k)*Math.min(w*.238,h*.211,172)
   if(active.length<=4){
    const shift=(active.length-1)/2-k
    coords.set(j,narrow?[w/2,h*.47+shift*Math.min(140,h/active.length)]:[w/2+shift*Math.min(245,w/active.length),h*.46])
   }else coords.set(j,[w/2+Math.cos(a)*r,h/2+Math.sin(a)*r])
   prior[j].filter(b=>active.includes(b)).forEach(b=>edges.push([b,j]))
  })
  historyList.filter(r=>!r.removed).forEach(r=>recordTopics(r).filter(b=>b!==r.i&&active.includes(b)&&!edges.some(e=>e.includes(b)&&e.includes(r.i))).forEach(b=>edges.push([b,r.i])))
 }else{
  coords.set(i,[w/2,h*.49])
  ;[prior[i],after(i)].forEach((group,s)=>{
   const total=group.length
   const limit=narrow?Math.max(2,Math.floor(w/132)):Math.max(2,Math.floor((h-56)/68))
   group=group.slice(0,limit)
   const count=group.length
   const y=narrow?(s?.78:.18):.49,x=narrow?.5:(s?.823:.177)
   if(count)notes.push([narrow?w/2:w*x,narrow?h*y-40:13,(s?afterLabel:beforeLabel)+(total>count?' · 共 '+total+' 项':'')])
   group.forEach((j,k)=>{
    const gap=k-(count-1)/2
    const cx=narrow?w*.5+gap*Math.min(w/count,158):w*x
    const cy=narrow?h*y:h*.52+gap*Math.min((h-48)/count,135)
    coords.set(j,[cx,cy]);edges.push(s?[i,j]:[j,i])
   })
  })
 }
 if(personal){
  const scale=Math.min(1,1.75/Math.sqrt(active.length))
  for(const [j,[x,y]] of coords)coords.set(j,[w/2+(x-w/2)*scale,h/2+(y-h/2)*scale])
 }
 const T=3.6
 const prev=animate?(gLive.size?gLive:gPrev):new Map(),ok=prev.size>0
 const fallback=prev.get(i)||[w/2,h*.49]
 const ghostIds=ok?[...prev.keys()].filter(j=>!coords.has(j)):[]
 const cur=new Map()
 for(const [j,p] of coords)cur.set(j,ok?(prev.get(j)||fallback):p)
 if(ok)for(const j of ghostIds)cur.set(j,prev.get(j))
 const angle=(A,B)=>Math.atan2(B[1]-A[1],B[0]-A[0])*180/Math.PI
 const delay=k=>'-'+(((k*.83)%T).toFixed(2))+'s'
 let markup='<svg><defs><linearGradient id="fg" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#87bde7" stop-opacity="0"/><stop offset=".28" stop-color="#87bde7" stop-opacity=".55"/><stop offset=".5" stop-color="#dcefff" stop-opacity="1"/><stop offset=".72" stop-color="#87bde7" stop-opacity=".55"/><stop offset="1" stop-color="#87bde7" stop-opacity="0"/></linearGradient></defs>'
 const haloDelay=new Map(),sparkPairs=[]
 edges.forEach(([a,b],k)=>{
  const A=cur.get(a),B=cur.get(b)
  if(!A||!B)return
  const [x1,y1,x2,y2]=cut(A,B)
  if(!haloDelay.has(b))haloDelay.set(b,delay(k))
  sparkPairs.push([a,b])
  markup+='<line class="edge" data-a="'+a+'" data-b="'+b+'" x1="'+x1.toFixed(1)+'" y1="'+y1.toFixed(1)+'" x2="'+x2.toFixed(1)+'" y2="'+y2.toFixed(1)+'"/>'
  markup+='<g class="spark" style="--x1:'+x1.toFixed(1)+'px;--y1:'+y1.toFixed(1)+'px;--x2:'+x2.toFixed(1)+'px;--y2:'+y2.toFixed(1)+'px;--rot:'+angle(A,B).toFixed(1)+'deg;animation-delay:'+delay(k)+'"><rect x="-52" y="-0.6" width="52" height="1.2" rx="0.6"/></g>'
 })
 markup+='</svg>'
 for(const [x,y,l] of notes)markup+='<small class="key" style="left:'+x+'px;top:'+y+'px">'+l+'</small>'
 if(personal)for(const [j,[x,y]] of coords){
  related(j).slice(-6).forEach((r,k)=>{
   const a=-.85+k*2.4,dx=Math.cos(a)*56,dy=Math.sin(a)*56
   markup+='<button class="leaf" title="'+esc(r.title)+'" aria-label="'+esc(r.title)+'" data-a="record" data-id="'+historyList.indexOf(r)+'" style="left:'+(x+dx)+'px;top:'+(y+dy)+'px;--rot:'+a+'rad"></button>'
  })
 }
 const mAll=typeof mastery!=='undefined'?mastery.allStats():[]
 for(const [j,[x,y]] of coords){
  const count=related(j).length,p=cur.get(j),[hx,hy]=[p[0],p[1]],hd=haloDelay.get(j),ms=mAll[j]
  const mCls=ms&&ms.status!=='unseen'?' m-'+ms.status:''
  const rCls=ms?.risk?.length&&ms.status!=='weak'?' m-risk':''
  const subLabel=weak.includes(j)?'<small class="weakPoint">待练习</small>':
   personal?(ms&&ms.score!=null?'<small>'+esc(ms.label)+' · '+ms.score+'%</small>'+(ms.risk?.length?'<small class="mRiskHint">前置待补</small>':''):(learningStatus(j)?'<small>'+esc(learningStatus(j))+'</small>':'')):
   count?' · '+count:''
  markup+='<button class="pin '+(j===i?'core ':'')+(count||mastered[j]||learningStatus(j)==='验证通过'?'live':'')+mCls+rCls+'" data-a="node" data-id="'+j+'" style="left:'+hx.toFixed(1)+'px;top:'+hy.toFixed(1)+'px">'+(hd?'<i class="halo" style="animation-delay:'+hd+'"></i>':'')+'<b></b><span>'+esc(topicName(j))+subLabel+'</span></button>'
 }
 for(const j of ghostIds){
  const [gx,gy]=prev.get(j)
  markup+='<button class="pin ghost" data-id="'+j+'" style="left:'+gx.toFixed(1)+'px;top:'+gy.toFixed(1)+'px"><b></b><span>'+esc(topicName(j))+'</span></button>'
 }
 plane.innerHTML='<div class="world">'+markup+'</div>'
 const world=$('.world')
 const settle=()=>{
  for(const [j,q] of coords){
   const el=plane.querySelector('.pin[data-id="'+j+'"]:not(.ghost)')
   if(el){el.style.left=q[0].toFixed(1)+'px';el.style.top=q[1].toFixed(1)+'px';el.style.transform=''}
  }
  const els=[...plane.querySelectorAll('.world .spark')]
  sparkPairs.forEach(([a,b],n)=>{
   const el=els[n],A=coords.get(a),B=coords.get(b)
   if(!el||!A||!B)return
   const [x1,y1,x2,y2]=cut(A,B)
   el.style.setProperty('--x1',x1.toFixed(1)+'px');el.style.setProperty('--y1',y1.toFixed(1)+'px')
   el.style.setProperty('--x2',x2.toFixed(1)+'px');el.style.setProperty('--y2',y2.toFixed(1)+'px')
   el.style.setProperty('--rot',angle(A,B).toFixed(1)+'deg')
  })
  world.classList.add('flowing');gPrev.clear();for(const [j,p] of coords)gPrev.set(j,p)
  gLive=new Map(coords)
  setTimeout(()=>plane.querySelectorAll('.pin.ghost').forEach(n=>n.remove()),460)
 }
 if(!ok||!animate){settle();transformGraph();return}
 const nodes=[...coords.keys()].map(j=>[j,plane.querySelector('.pin[data-id="'+j+'"]:not(.ghost)')]).filter(n=>n[1])
 const lines=[...plane.querySelectorAll('line.edge')].map(l=>({l,a:+l.dataset.a,b:+l.dataset.b}))
 const t0=performance.now(),span=620,ease=t=>t<.5?16*t*t*t*t*t:1-Math.pow(-2*t+2,5)/2
 cancelAnimationFrame(gAnim)
 gAnim=requestAnimationFrame(function step(now){
  const k=Math.min(1,(now-t0)/span),e=ease(k),pos=new Map()
  for(const [j,p] of cur){const q=coords.get(j)||p;pos.set(j,[p[0]+(q[0]-p[0])*e,p[1]+(q[1]-p[1])*e])}
  gLive=pos
  for(const [j,n] of nodes){const q=pos.get(j);if(!q)continue;n.style.left=q[0].toFixed(1)+'px';n.style.top=q[1].toFixed(1)+'px'}
  for(const {l,a,b} of lines){const A=pos.get(a),B=pos.get(b);if(!A||!B)continue;const [x1,y1,x2,y2]=cut(A,B);l.setAttribute('x1',x1.toFixed(1));l.setAttribute('y1',y1.toFixed(1));l.setAttribute('x2',x2.toFixed(1));l.setAttribute('y2',y2.toFixed(1))}
  if(k<1)gAnim=requestAnimationFrame(step);else settle()
 })
 transformGraph()
}
function transformGraph(){
 const world=$('.world');if(!world)return
 world.style.transform='translate('+offset[0]+'px,'+offset[1]+'px) scale('+zoomLevel+')'
 $('.percent').textContent=Math.round(zoomLevel*100)+'%'
}
function graphZoom(k,x=0,y=0){
 const z=Math.min(2.6,Math.max(.4,zoomLevel*k))
 offset=[x-(x-offset[0])*z/zoomLevel,y-(y-offset[1])*z/zoomLevel];zoomLevel=z;transformGraph()
}
function bindGraph(){
 const plane=$('#plane');if(!plane)return
 if(window.graphObserver)window.graphObserver.disconnect()
 window.graphObserver=new ResizeObserver(()=>{
  clearTimeout(window.graphResizeTimer)
  window.graphResizeTimer=setTimeout(()=>drawGraph(false,true),140)
 })
 window.graphObserver.observe(plane)
 plane.onwheel=e=>{e.preventDefault();const r=plane.getBoundingClientRect();graphZoom(Math.exp(-e.deltaY*.002),e.clientX-r.left-r.width/2,e.clientY-r.top-r.height/2)}
 plane.onpointerdown=e=>{if(!e.target.closest('button')){dragState=[e.clientX-offset[0],e.clientY-offset[1]];plane.setPointerCapture(e.pointerId);plane.classList.add('drag')}}
 plane.onpointermove=e=>{if(dragState){offset=[e.clientX-dragState[0],e.clientY-dragState[1]];transformGraph()}}
 plane.onpointerup=plane.onpointercancel=()=>{dragState=null;plane.classList.remove('drag')}
 drawGraph()
}
