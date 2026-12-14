// Each entry belongs to one server-selected book. Only view state goes into history.
const routes=(()=>{
 const labels={home:'主页',shelf:'书架',explore:'探索',map:'地图',split:'分屏',reader:'阅读',archive:'笔记',practice:'题库',paths:'学习路径'}
 const modes={reader:'read',...Object.fromEntries(Object.keys(labels).filter(x=>x!=='reader').map(x=>[x,x]))}
 const reading=s=>s==='reader'||s==='split'
 const currentBook=()=>volumes.find(v=>v.id===bookId)
 icons.person='M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21v-1a8 6 0 1 1 16 0v1'
 const cache=new Map()
 let parent=null,ready=false,leaving=false,restoring=false, timer
 function title(v){
  if(v.note)return '笔记'
  if(v.search)return '搜索'
  if(v.screen==='practice'&&v.exercise?.current)return '练习'
  if(v.screen==='archive'&&v.tab==='inbox')return '收集箱'
  if(v.panel==='guide')return '探索'
  if(v.panel==='toc')return '目录'
  if(v.panel==='full')return '搜索'
  return labels[v.screen]
 }
 function origin(v){
  return {name:title(v),screen:v.screen,overlay:!!(v.panel||v.note||v.search),catalog:v.screen==='practice'&&!v.exercise?.current&&!v.note,note:!!v.note}
 }
 function snapshot(){
  const v={screen,tab:archiveTab,top:$('#surface').scrollTop,started:!!state.started,page:pageNum,ratio:scrollYratio,
   scale:bookScale,browse,backPages:backPages.slice(-32),focus:focusId,personal,zoom:zoomLevel,offset:[...offset],
   nodes:nodeStack.slice(-32),trail:activeTrail?.id,panel,side:$('#content').scrollTop}
  if(screen==='practice')v.exercise=practice.snapshot()
  if(screen==='explore')v.goal=$('#goal')?.value
  if(panel==='toc')v.open=Array.from($('#content').querySelectorAll('details'),d=>d.open)
  if(panel==='full')v.term=$('#fulltext')?.value
  if(panel==='note'){v.memo=$('#memo')?.value;v.index=$('[data-a=saveMemo]')?.dataset.id}
  if(panel==='record')v.index=$('[data-a=saveRec]')?.dataset.id
  if(panel==='refs')v.index=$('#content [data-ref-index]')?.dataset.refIndex
  if($('dialog').open)v.search={term:$('#q').value,top:$('#results').scrollTop}
  if($('#notebook').open)v.note=notebook.snapshot()
  return v
 }
 function store(view=snapshot(),push=false){
  clearTimeout(timer)
  if(leaving||restoring)return
  const url=new URLSearchParams({book:bookId,open:modes[view.screen]})
  if(view.screen==='archive')url.set('tab',view.tab)
  history[push?'pushState':'replaceState']({lm:1,book:bookId,view,parent},'','?'+url)
 }
 function resume(v){
  restoring=true
  clearTimeout(gClick)
  closeSide();dismissMenu()
  if($('#notebook').open)notebook.suspend()
  if($('#refiner').open)collection.actions.rfClose()
  for(const modal of document.querySelectorAll('dialog[open]'))modal.close()
  screen=v.screen;archiveTab=v.tab||'memo'
  activeTrail=trails.find(t=>t.id===v.trail)
  if(v.restoreReading){
   state.page=v.page;state.ratio=v.ratio;state.started=v.started;save()
  }
  pageNum=reading(screen)?v.page:state.page
  scrollYratio=reading(screen)?v.ratio:state.ratio||0
  bookScale=v.scale;browse=v.browse;backPages=v.backPages||[]
  if(reading(screen)){state.page=pageNum;state.ratio=scrollYratio;state.started=true;save()}
  focusId=topics[v.focus]?v.focus:pageTopic(pageNum)
  personal=v.personal;nodeStack=[...v.nodes]
  if(screen==='practice')practice.restore(v.exercise)
  render()
  if($('#goal')&&v.goal){$('#goal').value=v.goal;$('#goal').oninput()}
  if(v.panel==='info'&&$('#plane'))info()
  if(v.panel==='guide'&&activeTrail)guide()
  if(v.panel==='chat')chat()
  if(v.panel==='note'){editMemo(v.index===''?undefined:+v.index);$('#memo').value=v.memo||''}
  if(v.panel==='record'&&historyList[v.index])record(v.index)
  if(v.panel==='refs'&&historyList[v.index])act.refs(v.index)
  if(v.panel==='toc'){
   toc();$('#content').querySelectorAll('details').forEach((d,k)=>d.open=!!v.open?.[k])
  }
  if(v.panel==='full')fullSearch(v.term||'',v.side)
  if($('#plane')){zoomLevel=v.zoom;offset=[...v.offset];transformGraph()}
  $('#content').scrollTop=v.side
  $('#surface').scrollTop=v.top
  if(v.search){act.search();$('#q').value=v.search.term;search();$('#results').scrollTop=v.search.top}
  if(v.note)notebook.resume(v.note)
  restoring=false
  paint()
 }
 function paint(){
  const here=currentBook(),bar=$('#routeBar'),inline=$('#readContext')
  bar.hidden=!!inline
  const target=inline||bar
  if(!$('.accountButton svg'))$('.accountButton').insertAdjacentHTML('afterbegin',icon('person'))
  const back=parent?.name||(screen==='shelf'?'':screen==='paths'?'探索':screen==='explore'?'主页':'书架')
  const label='返回'+back,shortTitle=here.title.split(/[（(]/)[0].trim()||here.title
  // The shelf is a permanent destination, independent of the previous view.
  const shelfOrigin=!parent||parent.screen==='shelf'&&!parent.overlay&&!parent.cross
  const showBack=back&&!(inline&&shelfOrigin)
  const up=showBack?'<button class="navBack" data-a="navBack" title="'+esc(label)+'" aria-label="'+esc(label)+'">'+icon('left')+'<span>'+esc(back)+'</span></button>':''
  const shelf=inline?B('shelf',(shelfOrigin?icon('left'):icon('grid'))+'<span>书架</span>','','readerShelf'):''
  target.innerHTML=up+shelf+
   '<button data-a="switchBook" class="switchBook" aria-label="切换教材，当前为'+esc(here.title)+'" aria-haspopup="menu" title="'+esc(here.title)+'">'+icon('book')+'<span>'+esc(shortTitle)+'</span>'+icon('down')+'</button>'
  if(inline)bar.innerHTML=''
  const btn=$('[data-a=return]')
  if(btn)btn.disabled=!backPages.length
  window.refreshAccount?.()
 }
 function back(){
  if(parent){store();history.back();return}
  go(screen==='paths'?'explore':screen==='explore'?'home':'shelf')
  store()
 }
 function run(a,execute,button){
  if(!ready||restoring)return execute()
  if(a==='navBack'||a==='pracBack'&&parent?.catalog)return back()
  const prev=snapshot()
  const top=!!button?.closest('nav')
  if(top&&a===screen){
   closeSide()
   if(a==='practice'&&prev.exercise.current){if(parent?.catalog)return back();act.pracBack()}
   else $('#surface').scrollTop=0
   store();return
  }
  if(a==='shelf'&&parent?.screen==='shelf'&&!parent.overlay&&!parent.cross)return back()
  if(top&&a!=='shelf'&&parent?.screen===a&&!parent.note&&!parent.cross)return back()
  if(a==='topic'&&screen!=='map'&&screen!=='split')nodeStack=[]
  if(top||['home','shelf','archive','practice'].includes(a))cache.set(prev.screen,prev)
  const finish=()=>{
   if(leaving)return
   const next=snapshot()
   const changed=prev.screen!==screen||prev.note&&!next.note&&['nbSource','nbChat','nbPractice'].includes(a)||
    prev.search&&!next.search&&a!=='esc'||screen==='practice'&&!prev.exercise?.current&&next.exercise.current||
    (a==='inbox'||a==='noteShelf')&&prev.tab!==next.tab||
    ['beginTrail','goalMatch','resumeTrail','stuck','diagnoseChat'].includes(a)&&next.trail!==prev.trail||
    ['page','source','hit'].includes(a)&&['info','toc','full','note','record','refs'].includes(prev.panel)&&prev.page!==next.page
   if(changed){
    // Consulting a reference should not replace the learner's last reading position.
    if(reading(screen)&&!reading(prev.screen)&&(prev.note||prev.search||['pracPage','source','page','hit'].includes(a))&&prev.panel!=='toc')prev.restoreReading=true
    store(prev)
    parent=origin(prev)
    store(next,true);paint()
   }else if(!['switchBook','options','more','view','account','navBack'].includes(a))store(next)
  }
  if(top&&cache.has(a)&&a!=='shelf'){
   const v=cache.get(a)
   resume({...v,panel:'',note:null,search:null})
  }else{
   const pending=execute()
   if(pending?.then)return pending.then(finish)
  }
  finish()
 }
 function swap(v,mode){
  const view=snapshot(),fromShelf=screen==='shelf'&&mode!=='shelf'
  store(view)
  const ticket=trailId()
  const query=new URLSearchParams({book:v.id,open:mode})
  if(mode==='archive')query.set('tab',archiveTab)
  try{
   const details={book:v.id,fromShelf,top:view.top,parent:fromShelf?parent:{...origin(view),cross:true,name:currentBook().title}}
   sessionStorage.setItem('lm.jump.'+ticket,JSON.stringify(details))
   query.set('jump',ticket)
  }catch{}
  leaving=true
  if(fromShelf&&query.has('jump'))location.replace('?'+query)
  else location.assign('?'+query)
 }
 function menuBooks(){
  const anchor=$('.switchBook')
  menu(anchor,'<strong>切换教材</strong>'+volumes.map((v,k)=>{
   const pos=bookmark(k)
   return B('selectBook','<span>'+esc(v.title)+'<small>'+(pos.progress==='新书'?'新书':'上次读到 PDF '+pos.page)+'</small></span>'+(v.id===bookId?icon('check'):''),k,'pickBook')
  }).join('')+B('shelf',icon('grid')+'打开书架')+(reading(screen)?B('archive',icon('sheet')+'我的笔记')+B('practice',icon('pencil')+'练习'):'')+B('account',icon('person')+'<span class="accountLabel">登录</span>'))
  window.refreshAccount?.()
 }
 function selectBook(k){
  if(volumes[k].id===bookId)return
  openVolume(k,modes[screen])
 }
 function start(){
  history.scrollRestoration='manual'
  const params=new URLSearchParams(location.search),key=params.get('book'),mode=params.get('open')
  let handoff
  try{
   const last=localStorage.getItem('lm.lastBook')
   if(!key&&(!mode||mode==='shelf')&&last!==bookId&&volumes.some(v=>v.id===last)){
    location.replace('?'+new URLSearchParams({book:last,open:'shelf'}));return
   }
   if(params.has('jump')){
    const ticket='lm.jump.'+params.get('jump')
    const pending=JSON.parse(sessionStorage.getItem(ticket))
    sessionStorage.removeItem(ticket)
    if(pending?.book===bookId)handoff=pending
   }
   localStorage.setItem('lm.lastBook',bookId)
  }catch{}
  const saved=history.state
  if(saved?.lm===1&&saved.book===bookId){
   parent=saved.parent;resume(saved.view)
  }else{
   parent=handoff?.parent||null
   if(handoff?.fromShelf){
    screen='shelf';render();$('#surface').scrollTop=handoff.top
    store();parent=origin(snapshot())
   }
   if(['memo','inbox','trails','qa','highlights','bookmarks'].includes(params.get('tab')))archiveTab=params.get('tab')
   if(mode==='inbox')archiveTab='inbox'
   if(mode==='case'&&key===bookId&&trailTarget()>=0)startTrail(trailTarget())
   else if(['read','start','toc','map','split'].includes(mode)&&key===bookId)openVolume(volumes.findIndex(v=>v.id===bookId),mode)
   else{
    screen=mode==='inbox'?'archive':Object.hasOwn(labels,mode)?mode:mode&&key?'home':'shelf'
    render()
    if(mode==='notes')notebook.actions.notebookExample()
    if(mode==='crop')collection.startWhenReady()
   }
   store(snapshot(),!!handoff?.fromShelf)
  }
  ready=true;paint()
  document.addEventListener('scroll',e=>{
   if(!['surface','viewport','content'].includes(e.target.id))return
   clearTimeout(timer)
   timer=setTimeout(()=>store(),180)
  },true)
  window.addEventListener('popstate',e=>{
   clearTimeout(timer)
   if(e.state?.lm!==1||e.state.book!==bookId)return
   parent=e.state.parent;resume(e.state.view)
  })
  window.addEventListener('pagehide',()=>{if(!leaving)store()})
  window.addEventListener('pageshow',e=>{
   leaving=false
   if(e.persisted){try{localStorage.setItem('lm.lastBook',bookId)}catch{}}
  })
 }
 return {start,run,swap,paint,menuBooks,selectBook,update:()=>{if(ready)store()}}
})()
