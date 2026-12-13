let findTerm='',selectionIds=[],pdf,PDF,renderId=0,bookScale=1,resizer,cover='',pdfReady,backPages=[],selectedText='',scrollYratio=0
async function openPDF(file){
 PDF=await import('./node_modules/pdfjs-dist/build/pdf.min.mjs')
 PDF.GlobalWorkerOptions.workerSrc='./node_modules/pdfjs-dist/build/pdf.worker.min.mjs'
 const options={cMapUrl:'./node_modules/pdfjs-dist/cmaps/',cMapPacked:true,standardFontDataUrl:'./node_modules/pdfjs-dist/standard_fonts/',isEvalSupported:false}
 const task=PDF.getDocument({...options,...(file?{data:await file.arrayBuffer()}:{url:'textbook.pdf'})})
 const doc=await task.promise
 if(doc.numPages!==746)throw Error('请选择这本书的 746 页中文版')
 pdf=doc
 const first=await pdf.getPage(1),v=first.getViewport({scale:1.5})
 const page=document.createElement('canvas');page.width=v.width;page.height=v.height
 await first.render({viewport:v,canvasContext:page.getContext('2d')}).promise
 const img=document.createElement('canvas');img.width=360;img.height=503
 const wide=v.width>v.height
 img.getContext('2d').drawImage(page,wide?v.width*.516:0,wide?v.height*.066:0,wide?v.width*.305:v.width,wide?v.height*.854:v.height,0,0,img.width,img.height)
 cover=img.toDataURL('image/jpeg',.92)
 document.querySelectorAll('.cover img').forEach(el=>el.src=cover)
}
function pdfView(){
 return '<section id="reader"><div class="readbar">'+I('toc','sidebar','教材目录')+I('fullsearch','search','搜索全书')+I('return','back','返回上一处')+'<div class="pagebar">'+I('prev','left','上一页')+'<input id="page" type="number" aria-label="PDF 页码" min="1" max="746" value="'+pageNum+'"><small>/ 746</small>'+I('next','right','下一页')+'</div>'+I('smaller','minus','缩小页面')+I('larger','plus','放大页面')+I('mark','star','添加或移除书签',state.bookmarks.includes(pageNum)?'marked':'')+'</div><button class="wake" data-a="wake" aria-label="显示阅读工具">'+icon('down')+'</button><div id="viewport"><div id="paper"></div></div></section>'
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
  paper.style.cssText='width:'+viewport.width+'px;height:'+viewport.height+'px;--scale-factor:'+scale
  paper.replaceChildren(canvas,layer)
  vp.scrollTop=scrollYratio*paper.offsetHeight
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
  paper.innerHTML='<div class="loading"><p>请载入《C Primer Plus》第 6 版中文 PDF（746 页）</p>'+B('file','选择本机 PDF','','primary')+'</div>'
 }
}
function bindPDF(){
 const vp=$('#viewport');if(!vp)return
 if(resizer)resizer.disconnect()
 let timer
 resizer=new ResizeObserver(()=>{clearTimeout(timer);timer=setTimeout(paintPDF,65)})
 resizer.observe(vp)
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
 if(!$('#paper')?.offsetHeight)return;scrollYratio=vp.scrollTop/Math.max(1,$('#paper').offsetHeight);state.ratio=scrollYratio;$('#float').hidden=true}
 $('#page').onkeydown=e=>{if(e.key==='Enter')e.target.blur()}
 $('#page').onchange=e=>movePage(+e.target.value)
 vp.onpointerup=()=>setTimeout(()=>{
  const s=getSelection(),txt=s.toString().trim()
  if(!txt||!s.rangeCount||!vp.contains(s.anchorNode))return
  selectedText=txt.slice(0,1200)
  selectionIds=Array.from(vp.querySelectorAll('.textLayer span')).flatMap((el,i)=>s.getRangeAt(0).intersectsNode(el)?[i]:[])
  const box=s.getRangeAt(0).getBoundingClientRect(),f=$('#float')
  f.innerHTML=B('explain',icon('spark')+' 提问')+B('findmap','知识关联')+B('highlight','高亮')+B('note','笔记')
  f.hidden=false;f.style.left=Math.max(6,Math.min(innerWidth-f.offsetWidth-8,box.left))+'px';f.style.top=Math.max(65,box.top-51)+'px'
 },0)
}
function movePage(n,remember=true,ratio=0){
 if(!Number.isInteger(n)||n<1||n>746){if($('#page'))$('#page').value=pageNum;return}
 rememberReading(pageNum)
 if(remember&&pageNum!==n)backPages.push({pageNum,scrollYratio,focusId})
 $('#reader')?.classList.remove('quiet')
 scrollYratio=ratio;pageNum=n;state.page=n;rememberReading(n);state.ratio=ratio;focusId=pageTopic(n);state.started=true;save()
 selectedText='';$('#float').hidden=true
 if(!$('#reader')){screen='reader';render()}
 else{
  $('#page').value=n
  $('[data-a="mark"]').classList.toggle('marked',state.bookmarks.includes(n))
  $('#location').textContent=locationName()
  paintPDF();drawGraph()
 }
 if(panel==='info')info()
 if(panel==='chat')chatContext()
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
$('#file').onchange=async e=>{
 const file=e.target.files[0];if(!file)return
 pdfReady=openPDF(file).catch(e=>toast(e.message))
 await pdfReady;paintPDF()
}
