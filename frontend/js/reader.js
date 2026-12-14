let noteSelection='',findTerm='',selectionIds=[],pdf,PDF,renderId=0,bookScale=1,resizer,cover='',pdfReady,backPages=[],selectedText='',scrollYratio=0,zoomTimer=0,browse=false,peekOrigin=null
try{cover=sessionStorage.getItem('primer-cover')||''}catch{}
async function loadDocument(file,url){

 const base=new URL('node_modules/pdfjs-dist/',document.baseURI).href
 PDF=await import(base+'build/pdf.min.mjs')
 PDF.GlobalWorkerOptions.workerSrc=base+'build/pdf.worker.min.mjs'
 const options={cMapUrl:base+'cmaps/',cMapPacked:true,standardFontDataUrl:base+'standard_fonts/',isEvalSupported:false}
 const task=PDF.getDocument({...options,...(file?{data:await file.arrayBuffer()}:{url})})
 return task.promise
}
async function openPDF(file){
 const url=isPrimer?'textbook.pdf':assetURL(bookId)+'book.pdf'
 const doc=await loadDocument(file,url)
 if(doc.numPages!==pageCount)throw Error('请选择对应的 '+pageCount+' 页 PDF')
 pdf=doc
 if(isPrimer)await primerCover(doc)
}
let coverPending=false
async function ensurePrimerCover(){
 if(window.studioLibrary?.publicDemo||isPrimer||cover||coverPending)return
 coverPending=true
 try{
  const doc=await loadDocument(null,'textbook.pdf')
  try{await primerCover(doc)}finally{await doc.destroy()}
 }catch{ /* The built-in textbook is optional. */ }
}
async function primerCover(doc){
 const first=await doc.getPage(1),v=first.getViewport({scale:1.5})
 const page=document.createElement('canvas');page.width=v.width;page.height=v.height
 await first.render({viewport:v,canvasContext:page.getContext('2d')}).promise
 const img=document.createElement('canvas');img.width=360;img.height=503
 const wide=v.width>v.height
 img.getContext('2d').drawImage(page,wide?v.width*.516:0,wide?v.height*.066:0,wide?v.width*.305:v.width,wide?v.height*.854:v.height,0,0,img.width,img.height)
 cover=img.toDataURL('image/jpeg',.92)
 try{sessionStorage.setItem('primer-cover',cover)}catch{}
 document.querySelectorAll('.cover img[data-primer]').forEach(el=>el.src=cover)
}
function pdfView(){
 return '<section id="reader"><div class="readbar">'+I('toc','sidebar','教材目录')+I('fullsearch','search','搜索全书')+I('return','back','返回上一处')+B('crop',icon('crop')+'<span>框选</span>','','cropBtn')+'<div class="pagebar">'+I('prev','left','上一页')+'<input id="page" type="number" aria-label="PDF 页码" min="1" max="'+pageCount+'" value="'+pageNum+'"><small>/ '+pageCount+'</small>'+I('next','right','下一页')+'</div>'+I('smaller','minus','缩小页面')+I('larger','plus','放大页面')+I('mark','star','添加或移除书签',state.bookmarks.includes(pageNum)?'marked':'')+I('browse','eye',browse?'退出浏览模式（恢复文字选中）':'浏览模式（只翻页，不选中文字）',browse?'marked':'')+'</div><button class="wake" data-a="wake" aria-label="显示阅读工具">'+icon('up')+'</button><div id="viewport"><div id="paper"></div></div></section>'
}
async function paintPDF(){
 const paper=$('#paper'),vp=$('#viewport')
 if(!paper)return
 const id=++renderId
 if(!pdf)paper.innerHTML='<p class="loading">正在打开原书…</p>'
 try{
  await pdfReady
  if(!pdf)throw Error()
  const page=await pdf.getPage(pageNum)
  if(id!==renderId||!paper.isConnected)return
  const natural=page.getViewport({scale:1}),scale=Math.min(870,Math.max(310,vp.clientWidth-44))*bookScale/natural.width
  const viewport=page.getViewport({scale}),dpr=Math.max(1.5,Math.min(2,devicePixelRatio))
  const canvas=document.createElement('canvas'),layer=document.createElement('div')
  layer.className='textLayer'
  canvas.width=Math.round(viewport.width*dpr);canvas.height=Math.round(viewport.height*dpr)
  await page.render({canvasContext:canvas.getContext('2d'),viewport,transform:[dpr,0,0,dpr,0,0]}).promise
  if(id!==renderId||!paper.isConnected)return
  const cssW=Math.round(viewport.width),cssH=Math.round(viewport.height)
  paper.style.cssText='width:'+cssW+'px;height:'+cssH+'px;--scale-factor:'+scale
  const resumeCrop=collection.active()
  if(resumeCrop)collection.stop()
  canvas.dataset.page=pageNum
  paper.replaceChildren(canvas,layer)
  if(resumeCrop)collection.actions.crop()
  const top=Math.round(scrollYratio*paper.offsetHeight)
  if(Math.abs(vp.scrollTop-top)>1)vp.scrollTop=top
  await new PDF.TextLayer({textContentSource:page.streamTextContent(),container:layer,viewport}).render()
  const bookmarks=state.highlights.filter(a=>a.page===pageNum)
  let spanNo=0
  for(const span of layer.querySelectorAll('span')){
   const txt=span.textContent.trim()
   if(txt&&bookmarks.some(a=>a.ids?.includes(spanNo)))span.classList.add('highlight')
   if(findTerm&&txt.toLowerCase().includes(findTerm.toLowerCase()))span.classList.add('match')
   spanNo++
  }
 }catch(err){
  if(paper.querySelector('canvas'))return
  paper.innerHTML='<div class="loading"><p>请载入《'+esc(activeBook.meta.book)+'》PDF（'+pageCount+' 页）</p>'+B('file','选择本机 PDF','','primary')+'</div>'
 }
}
// 缩放按 B 方案：不拉伸预览，只防抖，松手后才重绘一张清晰的
function zoomPDF(){clearTimeout(zoomTimer);zoomTimer=setTimeout(()=>{$('#paper')&&paintPDF()},160)}
function bindPDF(){
 const vp=$('#viewport');if(!vp)return
 if(resizer)resizer.disconnect()
 let timer
 resizer=new ResizeObserver(()=>{const fit=vp.clientWidth+'x'+vp.clientHeight;if(fit===vp.dataset.fit)return;vp.dataset.fit=fit;clearTimeout(timer);timer=setTimeout(paintPDF,65)})
 resizer.observe(vp)
 bindTurn()
 const reader=vp.closest('#reader'),bar=reader.querySelector('.readbar')
 let lastY=vp.scrollTop
 const wake=()=>reader.classList.remove('quiet')
 vp.onpointermove=e=>{if(e.pointerType==='mouse'&&e.clientY-vp.getBoundingClientRect().top<28)wake()}
 reader.onfocusin=e=>{if(bar.contains(e.target))wake()}
 vp.onclick=e=>{
  if(getSelection().isCollapsed&&e.detail===1)wake()
 }
 vp.onscroll=()=>{
  const y=vp.scrollTop
  if(y<44||y<lastY-9||y+vp.clientHeight>=vp.scrollHeight-2){wake();lastY=y}
  else if(y>lastY+32){
   if(!bar.matches(':hover')&&!bar.querySelector('input:focus,button:focus-visible')&&y>68)reader.classList.add('quiet')
   lastY=y
  }
 if(!$('#paper')?.offsetHeight)return;scrollYratio=vp.scrollTop/Math.max(1,$('#paper').offsetHeight);if(!peekOrigin)state.ratio=scrollYratio;$('#float').hidden=true}
 $('#page').onkeydown=e=>{if(e.key==='Enter')e.target.blur()}
 $('#page').onchange=e=>movePage(+e.target.value)
 vp.onpointerup=()=>setTimeout(()=>{
  if(browse||collection.active())return
  const s=getSelection(),txt=s.toString().trim()
  if(!txt||!s.rangeCount||!vp.contains(s.anchorNode))return
  noteSelection=txt
  selectedText=txt.slice(0,1200)
  selectionIds=Array.from(vp.querySelectorAll('.textLayer span')).flatMap((el,i)=>s.getRangeAt(0).intersectsNode(el)?[i]:[])
  const box=s.getRangeAt(0).getBoundingClientRect(),f=$('#float')
  f.innerHTML=B('stuck',icon('spark')+' 看不懂这里')+B('explain','提问')+B('collectText','收集')+B('studyText','收题')+B('highlight','高亮')
  f.hidden=false;f.style.left=Math.max(6,Math.min(innerWidth-f.offsetWidth-8,box.left))+'px';f.style.top=Math.max(65,box.top-51)+'px'
 },0)
}
function movePage(n,remember=true,ratio=0,dir=0,opts={}){
 collection.stop()
 if(!Number.isInteger(n)||n<1||n>pageCount){if($('#page'))$('#page').value=pageNum;return}
 const peeking=!!opts.peek
 if(!peeking){
  peekOrigin=null
  rememberReading(pageNum)
  if(remember&&pageNum!==n)backPages.push({pageNum,scrollYratio,focusId})
 }
 $('#reader')?.classList.remove('quiet')
 scrollYratio=ratio;pageNum=n;focusId=pageTopic(n)
 if(!peeking){state.page=n;rememberReading(n);state.ratio=ratio;state.started=true;save()}
 selectedText='';$('#float').hidden=true
 if(!$('#reader')){screen='reader';render()}
 else{
  $('#page').value=n
  $('[data-a="mark"]').classList.toggle('marked',state.bookmarks.includes(n))
  $('#location').textContent=locationName()
  if(dir)pageTurnAnimate(dir);else paintPDF()
  drawGraph()
 }
 if(panel==='info')info()
 if(panel==='chat')chatContext()
}
function peekPage(n,label,onReturn,buttonId=''){
 if(!Number.isInteger(+n)||+n<1||+n>pageCount)return
 peekOrigin={page:state.page,ratio:state.ratio||0,focusId:pageTopic(state.page),onReturn}
 closeSide()
 movePage(+n,false,0,0,{peek:true})
 document.querySelectorAll('#practiceReturn,.peekBack').forEach(el=>el.remove())
 const back=document.createElement('button')
 if(buttonId)back.id=buttonId
 back.className='nbBack peekBack'
 back.innerHTML=icon('left')+' '+esc(label||'返回')
 back.onclick=()=>{
  const origin=peekOrigin
  peekOrigin=null
  back.remove()
  if(origin){
   pageNum=origin.page;scrollYratio=origin.ratio;focusId=origin.focusId
   origin.onReturn?.()
  }
 }
 document.body.appendChild(back)
}
function restorePage(){
 const p=backPages.pop()
 if(!p)return toast('还没有其他阅读位置')
 movePage(p.pageNum,false,p.scrollYratio);focusId=p.focusId;drawGraph();if(panel==='chat')chatContext()
}
function locationName(){const c=chapterAt(pageNum);return c?(isNaN(+c.number)?'附录 ':'第 ')+c.number+(isNaN(+c.number)?'　':' 章　')+c.title:'封面与前言'}
function toggleMark(){
 state.bookmarks=state.bookmarks.includes(pageNum)?state.bookmarks.filter(p=>p!==pageNum):[pageNum,...state.bookmarks]
 save();$('[data-a="mark"]').classList.toggle('marked',state.bookmarks.includes(pageNum));toast(state.bookmarks.includes(pageNum)?'已保存书签':'已移除书签')
}
// 浏览模式：只翻页、禁用文字选中，避免拖拽翻页和选中打架
function setBrowse(on){
 browse=on
 $('#viewport')?.classList.toggle('browse',on)
 if(on){getSelection()?.removeAllRanges();$('#float').hidden=true}
 const b=$('[data-a="browse"]')
 if(b){const t=on?'退出浏览模式（恢复文字选中）':'浏览模式（只翻页，不选中文字）';b.classList.toggle('marked',on);b.title=t;b.setAttribute('aria-label',t)}
 toast(on?'浏览模式：拖拽只翻页':'已退出浏览模式，可正常选中文字')
}
$('#file').onchange=async e=>{
 const file=e.target.files[0];if(!file)return
 pdfReady=openPDF(file).catch(e=>toast(e.message))
 await pdfReady;paintPDF()
}

// —— v0.9 翻页：稳定 + 丝滑过场（旧页滑出、新页滑入），去掉指针卷边 ——
let turning=false
async function pageTurnAnimate(dir){
 const p=$('#paper'),vp=$('#viewport')
 if(!p||!vp)return
 if(turning)return paintPDF()
 turning=true
 const oldCv=p.querySelector('canvas')
 let ghost=null
 if(oldCv){
  ghost=document.createElement('div');ghost.className='turn-ghost'
  ghost.style.cssText='position:absolute;z-index:3;pointer-events:none;left:'+p.offsetLeft+'px;top:'+p.offsetTop+'px;width:'+p.offsetWidth+'px;height:'+p.offsetHeight+'px'
  const gcv=document.createElement('canvas');gcv.width=oldCv.width;gcv.height=oldCv.height
  gcv.getContext('2d').drawImage(oldCv,0,0)
  ghost.appendChild(gcv)
  vp.appendChild(ghost)
 }
 await paintPDF()
 if(ghost){
  const a=ghost.animate([
   {transform:'translateX(0) rotate(0deg)',opacity:1},
   {transform:'translateX('+(-dir*80)+'px) rotate('+(-dir*2.5)+'deg)',opacity:0}
  ],{duration:300,easing:'cubic-bezier(.45,0,.65,1)'})
  a.onfinish=()=>ghost.remove()
 }
 p.animate([
  {transform:'translateX('+(dir*56)+'px)',opacity:0},
  {transform:'translateX(0)',opacity:1}
 ],{duration:340,easing:'cubic-bezier(.2,.7,.3,1)'})
 turning=false
}
function pageTurn(dir){if(!turning)movePage(pageNum+dir,false,0,dir)}
function bindTurn(){
 const vp=$('#viewport')
 if(!vp||vp.dataset.turnBound)return
 vp.dataset.turnBound='1'
 let down=null
 vp.addEventListener('pointerdown',e=>{
  if(e.button!==0||turning||collection.active())return
  down={x:e.clientX,y:e.clientY,t:performance.now()}
 },true)
 vp.addEventListener('pointerup',e=>{
  if(!down||collection.active())return
  const dx=e.clientX-down.x,dy=e.clientY-down.y,dt=performance.now()-down.t
  down=null
  if(turning)return
  if(!browse&&!getSelection().isCollapsed)return
  // 1) 没有选中文字时才把横向滑动解释为翻页。
  if(Math.abs(dx)>70&&Math.abs(dx)>Math.abs(dy)*1.2){
   if(!browse)getSelection()?.removeAllRanges()
   return pageTurn(dx<0?1:-1)
  }
  // 2) 点两侧翻页
  if(!browse&&!getSelection().isCollapsed)return
  const pp=document.querySelector('#paper'),pr=pp?pp.getBoundingClientRect():vp.getBoundingClientRect()
  const fx=(e.clientX-pr.left)/pr.width
  if(dt<500&&Math.abs(dx)<6&&Math.abs(dy)<6){
   if(fx<.16)pageTurn(-1);else if(fx>.84)pageTurn(1)
  }
 },true)
}
