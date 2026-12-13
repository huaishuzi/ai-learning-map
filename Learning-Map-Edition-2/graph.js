// Directed learning suggestions, independent of the book's chapter order.
const prior=[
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
const pageTopic=p=>p===312?30:Math.max(0,owner(entryAt(p)))
const sampleFor=i=>[6,8,11,5,7,10,0,1,2,3,4,9,12,13,14].find(k=>library[k][0]===i||conceptLinks[k].includes(i))
const topicName=i=>topics[i]?.title||'未分类'
const recordTopics=r=>unique([r.i,...(conceptLinks[r.k]||[])].filter(i=>topics[i]))
function referenceList(i,r){
 const keys=r?[r.k]:library.flatMap((l,j)=>l[0]===i?[j]:[])
 return unique([r?.ref,...topics[i]?.refs.slice(0,1)||[],...keys.flatMap(k=>sources[k]||[]),...topics[i]?.refs||[],...(topics[i]?.also||[]).map(id=>topics.find(t=>t.id===id)?.refs[0])].filter(n=>byNum[n]))
}
const steps=['程序与构建','数据与表达式','流程与交互','函数、指针与内存','文件、类型与工具','数据结构']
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
 return '<section id="graph"><div class="bar graphbar"><div class="switch">'+B('local','知识关系','',personal?'':'on')+B('personal','我的地图','',personal?'on':'')+'</div>'+B('info',icon('sidebar')+' 详情')+'</div><div id="plane"></div><div class="zoom">'+I('out','minus','缩小')+B('fit','100%','','percent')+I('in','plus','放大')+'</div></section>'
}
function drawGraph(reset=true){
 const plane=$('#plane')
 if(!plane)return
 if(reset){zoomLevel=1;offset=[0,0]}
 const w=plane.clientWidth,h=plane.clientHeight,i=focusId
 const narrow=w<620&&h>395,coords=new Map(),edges=[],notes=[],active=unique(historyList.filter(r=>!r.removed&&topics[r.i]).map(r=>r.i))
 if(personal){
  if(!active.length){plane.innerHTML='<div class="empty">'+icon('network')+'<h2>从一个问题开始</h2><p>提问后，归档的知识会在这里生长。</p>'+B('chat','向 AI 提问','','primary')+'</div>';return}
  active.forEach((j,k)=>{
   const a=k*2.4,r=Math.sqrt(k)*Math.min(w*.238,h*.211,172)
   coords.set(j,[w/2+Math.cos(a)*r,h/2+Math.sin(a)*r])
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
   notes.push([narrow?w/2:w*x,narrow?h*y-40:13,(s?'后续学习':'前置知识')+(total>count?' · 共 '+total+' 项':'')])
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
 let markup='<svg><defs><marker id="arr" markerWidth="7" markerHeight="7" refX="5" refY="3" orient="auto"><path d="M0 0L5 3L0 6" stroke="#8e8e93" fill="none"/></marker></defs>'
 for(const [a,b] of edges){
  const [x,y]=coords.get(a),[u,v]=coords.get(b),d=Math.hypot(x-u,y-v)||1
  markup+='<line x1="'+x+'" y1="'+y+'" x2="'+(u-(u-x)*22/d)+'" y2="'+(v-(v-y)*22/d)+'" marker-end="url(#arr)"/>'
 }
 markup+='</svg>'
 for(const [x,y,l] of notes)markup+='<small class="key" style="left:'+x+'px;top:'+y+'px">'+l+'</small>'
 if(personal)for(const [j,[x,y]] of coords){
  related(j).slice(-6).forEach((r,k)=>{
   const angle=-.85+k*2.4,dx=Math.cos(angle)*56,dy=Math.sin(angle)*56
   markup+='<button class="leaf" title="'+esc(r.title)+'" aria-label="'+esc(r.title)+'" data-a="record" data-id="'+historyList.indexOf(r)+'" style="left:'+(x+dx)+'px;top:'+(y+dy)+'px;--rot:'+angle+'rad"></button>'
  })
 }
 for(const [j,[x,y]] of coords){
  const count=related(j).length
  markup+='<button class="pin '+(j===i?'core ':'')+(count||mastered[j]?'live':'')+'" data-a="node" data-id="'+j+'" style="left:'+x+'px;top:'+y+'px"><b></b><span>'+esc(topicName(j))+(count?' · '+count:'')+'</span></button>'
 }
 plane.innerHTML='<div class="world">'+markup+'</div>'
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
 window.graphObserver=new ResizeObserver(()=>drawGraph(false));window.graphObserver.observe(plane)
 plane.onwheel=e=>{e.preventDefault();const r=plane.getBoundingClientRect();graphZoom(Math.exp(-e.deltaY*.002),e.clientX-r.left-r.width/2,e.clientY-r.top-r.height/2)}
 plane.onpointerdown=e=>{if(!e.target.closest('button')){dragState=[e.clientX-offset[0],e.clientY-offset[1]];plane.setPointerCapture(e.pointerId);plane.classList.add('drag')}}
 plane.onpointermove=e=>{if(dragState){offset=[e.clientX-dragState[0],e.clientY-dragState[1]];transformGraph()}}
 plane.onpointerup=plane.onpointercancel=()=>{dragState=null;plane.classList.remove('drag')}
 drawGraph()
}
