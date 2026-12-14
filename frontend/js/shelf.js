Object.assign(icons,{
 dots:'M5 11a1 1 0 1 0 .01 2A1 1 0 1 0 5 11M12 11a1 1 0 1 0 .01 2A1 1 0 1 0 12 11M19 11a1 1 0 1 0 .01 2A1 1 0 1 0 19 11',
 list:'M3 5h18M3 10h18M3 15h18M3 20h11',
 grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 check:'M4 12l5 5L20 6'
})
const volumes=[...(window.studioLibrary?.publicDemo?[]:[{id:'primer',title:'C Primer Plus',first:1,last:book.meta.pages,label:'第 6 版 · 中文版',subtitle:'Stephen Prata'}]),
 ...(window.studioLibrary?.items||[]).map(m=>({id:m.id,title:m.book,first:1,last:m.pages,label:m.pages+' 页',subtitle:m.author}))]
function rememberReading(page){state.page=page}
function bookmark(k){
 const v=volumes[k]
 let saved={},hasStudy=false
 try{
  saved=v.id===bookId?state:JSON.parse(localStorage.getItem(storagePrefix(v.id)+'work')||'{}')
  if(!saved.started){
   const pr=JSON.parse(localStorage.getItem(storagePrefix(v.id)+'practice.v1')||'{}')
   const tr=JSON.parse(localStorage.getItem(storagePrefix(v.id)+'trails')||'[]')
   hasStudy=!!(Object.keys(pr?.rows||{}).length||tr?.length)
  }
 }catch{}
 return {page:saved.started?saved.page:1,progress:saved.started?Math.max(1,Math.round(saved.page/v.last*100))+'%':hasStudy?'学习中':'新书'}
}
function openVolume(k,mode){
 const v=volumes[k]
 if(v.id!==bookId){
  location.assign('?'+new URLSearchParams({book:v.id,open:mode}))
  return
 }
 closeSide()
 if(mode==='map'){focusId=pageTopic(bookmark(k).page);personal=false;go('map')}
 else if(mode==='toc')toc()
 else movePage(mode==='start'?1:bookmark(k).page,false,mode==='start'?0:state.ratio||0)
}
function shelf(){
 ensurePrimerCover()
 const ids=volumes.map((_,k)=>k)
 return '<div class="library '+(state.list?'libraryList':'')+'"><h1>书架</h1><div class="volumes">'+ids.map(k=>{
 const v=volumes[k],b=bookmark(k)
 return '<article class="volume"><button class="openBook" data-a="volume" data-id="'+k+'" aria-label="阅读'+esc(v.title)+'" title="'+esc(v.title)+' · '+esc(v.label)+'">'+jacket(v.id)+'</button><div class="volumeDesc"><h2>'+esc(v.title)+'</h2><p>'+esc(v.label)+'　·　'+esc(v.subtitle)+'</p></div><div class="bookMeta"><span class="'+(b.progress!=='新书'?'progress':'')+'" style="--read:'+b.progress+'">'+b.progress+'</span><button data-a="more" data-id="'+k+'" aria-label="'+esc(v.title)+' 选项">'+icon('dots')+'</button></div></article>'
 }).join('')+'</div><small class="total">'+volumes.length+' 本书'+'</small></div>'
}
function dismissMenu(){$('#pop').hidden=true}
function menu(anchor,html){
 const pop=$('#pop'),rect=anchor.getBoundingClientRect()
 if(!pop.hidden&&pop.anchor===anchor)return dismissMenu()
 pop.anchor=anchor;pop.innerHTML=html;pop.hidden=false
 pop.style.left=Math.max(8,Math.min(innerWidth-pop.offsetWidth-10,rect.right-pop.offsetWidth))+'px'
 const below=rect.bottom+pop.offsetHeight+10<innerHeight
 pop.style.top=(below?rect.bottom+7:Math.max(5,rect.top-pop.offsetHeight-7))+'px'
 pop.style.transformOrigin=(rect.left+rect.width/2-pop.offsetLeft)+'px '+(below?'top':'bottom')
}
window.addEventListener('resize',dismissMenu)
$('#surface').addEventListener('scroll',dismissMenu)
const shelfActions={
 view:()=>{state.list=!state.list;save();render()},

 volume:k=>openVolume(k,'read'),
 start:k=>openVolume(k,'start'),
 options:()=>menu($('[data-a=options]'),(screen==='shelf'?B('file',icon('plus')+'载入本书 PDF')+B('chat',icon('spark')+'AI 对话'):B('shelf',icon('book')+'返回书架'))+B('toc',icon('list')+'教材目录')+B('archive',icon('clock')+'学习档案')+B('noteShelf',icon('pencil')+'我的笔记')+B('exportBackup',icon('download')+'导出学习备份')+B('importBackup',icon('plus')+'导入学习备份')),
 more:k=>{
  const v=volumes[k]
  menu($('[data-a=more][data-id="'+k+'"]'),'<strong>'+esc(v.title)+'</strong><small>'+esc(v.label)+'　·　PDF '+v.first+' – '+v.last+'</small>'+B('volume',icon('book')+'打开阅读器',k)+B('start',icon('back')+'从头阅读',k)+B('volumeMap',icon('network')+'查看知识地图',k)+B('volumeToc',icon('list')+'教材目录',k))
 },
 volumeMap:k=>openVolume(k,'map'),volumeToc:k=>openVolume(k,'toc'),
 exportBackup:()=>{
  const prefix=storagePrefix(bookId),dump={}
  for(let k=0;k<localStorage.length;k++){
   const key=localStorage.key(k)
   if(key?.startsWith(prefix))dump[key.slice(prefix.length)]=localStorage.getItem(key)
  }
  const url=URL.createObjectURL(new Blob([JSON.stringify({version:1,bookId,exportedAt:Date.now(),data:dump},null,2)],{type:'application/json'}))
  const a=document.createElement('a');a.href=url;a.download='learning-map-backup-'+bookId.slice(0,12)+'.json';a.click()
  setTimeout(()=>URL.revokeObjectURL(url),3000);toast('已导出本书学习记录备份')
 },
 importBackup:()=>{
  const input=document.createElement('input');input.type='file';input.accept='.json,application/json'
  input.onchange=async e=>{
   const file=e.target.files?.[0];if(!file)return
   try{
    const parsed=JSON.parse(await file.text())
    if(!parsed?.data||typeof parsed.data!=='object')throw Error()
    const prefix=storagePrefix(parsed.bookId||bookId)
    for(const [k,v] of Object.entries(parsed.data))if(typeof v==='string')localStorage.setItem(prefix+k,v)
    toast('备份已恢复，正在刷新…');setTimeout(()=>location.reload(),600)
   }catch{toast('备份文件格式无效')}
  }
  input.click()
 }
}
