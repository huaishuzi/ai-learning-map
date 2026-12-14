// Shared textbook and personal cards stay separate. Image bytes live outside localStorage.
const calculusId='07098d21ea0f4ad6c42020ac562d2ca3a070265cd02572d68d09b447ab7438ee'
function getPracticeBank(){
 const main=bookId===calculusId?questionBank.map(q=>({...q,source:'精选练习'})):[]
 return main.concat(collection.questions())
}
Object.assign(icons,{
 crop:'M8 3H4a1 1 0 0 0-1 1v4m13-5h4a1 1 0 0 1 1 1v4M3 16v4a1 1 0 0 0 1 1h4m13-5v4a1 1 0 0 1-1 1h-4M7 8h10v8H7z',
 tray:'M3 14l3-10h12l3 10v6H3zm0 0h6l1 2h4l1-2h6'
})
const collection=(()=>{
 const modal=$('#refiner'),key=storagePrefix(bookId)+'inbox.v1'
 const labels={exercise:'练习',region:'框选',chat:'问答',quote:'原书',refined:'笔记'}
 const cache=new Map(),checked=new Set()
 let db,invalid=false,activeCrop=null,staged,processing,proposal
 function read(){
  try{
   const d=JSON.parse(localStorage.getItem(key)||'{"items":[],"questions":[]}')
   if(!Array.isArray(d.items)||!Array.isArray(d.questions))throw Error()
   return d
  }catch{invalid=true;return {items:[],questions:[]}}
 }
 let data=read()
 const find=id=>data.items.find(m=>m.id===id)
 const image=id=>cache.get(id)
 const picture=m=>!m.imageId?'':image(m.imageId)?'<img class="clipImage" src="'+image(m.imageId)+'" alt="原书框选区域">':'<small data-picture="'+esc(m.imageId)+'">原图暂不可用</small>'
 function write(d){
  try{
   if(invalid)throw Error()
   localStorage.setItem(key,JSON.stringify(d));data=d;return true
  }catch{say('未写入，请检查此浏览器的存储空间。');return false}
 }
 const refresh=()=>{if(screen==='archive'&&!modal.open)render()}
 function say(s){
  if(modal.open)$('#rfStatus').textContent=s
  else toast(s)
 }
 async function transfer(id,payload,ownerId=bookId){
  const store=await(db??=new Promise((ok,no)=>{
   const r=indexedDB.open('learning-map-clips',1)
   r.onupgradeneeded=()=>r.result.createObjectStore('images')
   r.onsuccess=()=>ok(r.result)
   r.onerror=()=>no(r.error)
  }))
  return new Promise((ok,no)=>{
   const tx=store.transaction('images',payload?'readwrite':'readonly')
   const bag=tx.objectStore('images'),path=ownerId+'/'+id
   const r=payload?bag.put(payload,path):bag.get(path)
   tx.oncomplete=()=>ok(payload||r.result)
   tx.onabort=()=>no(tx.error)
  })
 }
 async function init(){
  const ids=new Set([...data.items,...data.questions,...notebook.attachments()].map(m=>m.imageId).filter(Boolean))
  await Promise.all([...ids].map(async id=>{
   try{
    const v=await transfer(id)||(bookId===legacyId?await transfer(id,null,'primer'):null)
    if(typeof v==='string'&&/^data:image\/(png|jpeg);base64,[A-Za-z0-9+/=]+$/.test(v))cache.set(id,v)
   }catch{ /* Keep text and page references if a browser disallows IndexedDB. */ }
  }))
  if(!ids.size)return
  document.querySelectorAll('[data-picture]').forEach(el=>{const imageId=el.dataset.picture;if(cache.has(imageId))el.outerHTML=picture({imageId})})
  if(screen==='practice')render()
 }
 function add(m,silent=false){
  const item={...m,id:m.id||trailId(),at:Date.now(),topic:topics[m.i]?.id}
  if(!find(item.id)&&!write({...data,items:[item,...data.items]}))return null
  getSelection()?.removeAllRanges()
  if(!silent){
   refresh()
   toast('已放入收集箱')
   $('#toast').insertAdjacentHTML('beforeend',B('inbox','查看'))
  }
  return item
 }
 function current(){
  return {kind:'quote',title:topicName(guidePageTopic(pageNum)),text:noteSelection||selectedText,i:guidePageTopic(pageNum),page:pageNum,ratio:scrollYratio,trail:trailOnPage(pageNum)}
 }
 function stop(){
  if(!activeCrop)return
  activeCrop.overlay.remove();activeCrop.tip.remove();activeCrop=null
  $('#reader')?.classList.remove('cropping')
  $('.cropBtn')?.setAttribute('aria-pressed','false')
 }
 function startWhenReady(){
  if(!$('#reader'))movePage(bookId===calculusId&&!state.started?225:pageNum)
  const n=pageNum
  let times=0
  const check=()=>{
   if(!$('#reader')||pageNum!==n)return
   if(+$('#paper canvas')?.dataset.page===n){if(!activeCrop)crop();return}
   if(times++<100)setTimeout(check,100)
   else toast('请先载入本书 PDF')
  }
  check()
 }
 function crop(){
  if(activeCrop){stop();return}
  const vp=$('#viewport'),canvas=$('#paper canvas')
  if(!vp||+canvas?.dataset.page!==pageNum){toast('等页面显示后再框选');return}
  selectedText='';noteSelection='';getSelection()?.removeAllRanges();$('#float').hidden=true
  $('#toast').hidden=true
  const overlay=document.createElement('div'),tip=document.createElement('div')
  overlay.className='cropOverlay';overlay.innerHTML='<div hidden></div>'
  tip.className='cropTip';tip.innerHTML='拖动框选原书区域'+B('stopCrop','取消')
  $('#reader').classList.add('cropping');$('.cropBtn').setAttribute('aria-pressed','true')
  $('#reader').append(tip);$('#paper').append(overlay)
  const border=overlay.firstChild
  let from
  activeCrop={overlay,tip}
  const point=e=>{
   const b=canvas.getBoundingClientRect()
   return [Math.min(1,Math.max(0,(e.clientX-b.left)/b.width)),Math.min(1,Math.max(0,(e.clientY-b.top)/b.height))]
  }
  function bounds(e){
   const [x,y]=point(e)
   return [Math.min(x,from[0]),Math.min(y,from[1]),Math.abs(from[0]-x),Math.abs(from[1]-y)]
  }
  overlay.onpointerdown=e=>{
   if(!e.isPrimary||e.button!==0)return
   e.preventDefault()
   from=point(e);overlay.setPointerCapture(e.pointerId)
  }
  overlay.onpointermove=e=>{
   if(!from||!e.isPrimary)return
   const [x,y,w,h]=bounds(e)
   border.hidden=false
   Object.assign(border.style,{left:x*100+'%',top:y*100+'%',width:w*100+'%',height:h*100+'%'})
  }
  overlay.onpointercancel=stop
  overlay.onpointerup=e=>{
   if(!from||!e.isPrimary)return
   const [x,y,w,h]=bounds(e)
   from=null
   if(w*canvas.clientWidth<16||h*canvas.clientHeight<12){border.hidden=true;toast('请框选稍大一些的区域');return}
   const width=canvas.width*w,height=canvas.height*h,scale=Math.min(1,1700/Math.max(width,height))
   const cut=document.createElement('canvas')
   cut.width=Math.round(width*scale);cut.height=Math.round(height*scale)
   cut.getContext('2d').drawImage(canvas,x*canvas.width,y*canvas.height,width,height,0,0,cut.width,cut.height)
   const m={...current(),kind:'region',text:'',rect:[x,y,w,h],ratio:Math.max(0,y-.08),imageId:trailId()}
   const bytes=cut.toDataURL('image/jpeg',.94)
   cache.set(m.imageId,bytes)
   stop();process(m,'capture')
  }
 }
 function html(){
  const total=data.items.length
  if(!total)return '<div class="empty">'+icon('tray')+'<h2>收集值得回看的片段</h2><p>框选教材里的公式和例题，或从问答与练习中收集关键步骤。</p>'+B('beginCrop',icon('crop')+' 去原书框选','','launch')+'</div>'
  return '<div class="inboxHead">'+B('toggleClips',checked.size===total?'取消全选':'全选')+
   '<small>'+checked.size+' / '+total+'</small>'+B('beginCrop',icon('crop')+' 框选')+
   B('compileClips','合成笔记','','launch')+'</div>'+
   data.items.map(m=>'<div class="clipRow"><button role="checkbox" aria-label="选择材料" aria-checked="'+checked.has(m.id)+'" data-a="pickClip" data-id="'+esc(m.id)+'">'+icon('check')+'</button>'+
   '<div class="clipCopy"><small>'+esc(labels[m.kind]||'材料')+(m.page?B('page','PDF '+m.page+icon('right'),m.page):'')+'</small><strong>'+esc(m.title)+'</strong>'+picture(m)+
   '<p>'+esc(m.text)+'</p><div class="clipOps">'+B('editClip',icon('spark')+' 整理',m.id)+
   B('makeCard',m.questionId?'去练习':'收题',m.id)+B('removeClip','移出',m.id)+'</div></div></div>').join('')
 }
 function close(){
  processing?.abort();processing=null;proposal=null
  if(staged?.imageId&&!find(staged.id)&&!data.questions.some(q=>q.imageId===staged.imageId))cache.delete(staged.imageId)
  staged=null;modal.close();modal.innerHTML=''
 }
 function process(m,mode){
  staged={...m,id:m.id||trailId(),mode}
  const q=mode==='question',capturing=mode==='capture'
  const top='<div class="rfHead"><strong>'+({note:'整理摘录',question:'加入题库',capture:'原书框选'})[mode]+'</strong>'+
   '<span>'+(m.page?'PDF '+m.page:'')+'</span>'+I('rfClose','close','关闭')+'</div>'
  const original=picture(m)+(m.text?'<blockquote>'+esc(m.text)+'</blockquote>':'')
  const actions=capturing?B('rfAgain','重选')+B('rfToNote',icon('spark')+' AI 整理')+B('rfToCard','收题')+B('rfCollect',icon('tray')+' 收集','','launch'):
    B('rfAI',icon('spark')+(q?'AI 识别':'AI 提炼'))+B('rfSave',q?'保存题目':'加入笔记','','launch')
  const fields=capturing?'':'<div class="rfFields"><label>标题<input id="rfTitle" maxlength="100" value="'+esc(m.title)+'"></label>'+
   '<div><label>'+(q?'题型':'分类')+'<input id="rfKind" maxlength="38" value="'+(q?'自选题':'摘录')+'"></label>'+
   '<label>关联知识点<select id="rfTopic"><option value="">暂不关联</option>'+topics.map((_,i)=>'<option value="'+i+'" '+(i===m.i?'selected':'')+'>'+esc(topicName(i))+'</option>').join('')+'</select></label></div>'+
   '<label>'+(q?'题干':'笔记内容')+'<textarea id="rfBody" rows="4" placeholder="'+(q?'可直接使用原图作题，也可以补写题干':'填写要记住的关键内容，也可以仅保留原图')+'">'+esc(m.text)+'</textarea></label>'+
   (q?'<label>提示<input id="rfHint"></label><label>参考解析<textarea id="rfSolution" rows="3" placeholder="选填，作答后显示"></textarea></label>':'')+'</div>'
  modal.className=capturing?'rfCapture':'rfEditing'
  modal.innerHTML=top+'<div class="rfMain"><div class="rfOriginal">'+original+'</div>'+fields+'</div>'+
   '<div id="rfStatus" role="status">'+(capturing?'原图与页码会一起保留。':'可手动编辑。AI 处理前会请你确认发送范围。')+'</div><div class="rfButtons">'+actions+'</div>'
  if(!modal.open)modal.showModal()
 }
 modal.addEventListener('cancel',e=>{e.preventDefault();close()})
 async function persist(m){
  if(m.imageId&&image(m.imageId)){
   try{await transfer(m.imageId,image(m.imageId))}
   catch{say('无法保存图片，请检查浏览器存储权限与剩余空间。');return false}
  }
  return true
 }
 async function store(mode){
  const original=staged,q=mode==='question',raw=mode==='capture'
  const title=raw?original.title:$('#rfTitle').value.trim()
  const text=raw?'':$('#rfBody').value.trim()
  const i=raw?original.i:$('#rfTopic').value===''?null:+$('#rfTopic').value
  if(!title)return say('请填写标题')
  if(!text&&!image(original.imageId))return say('请填写内容或保留原图')
  if(!await persist(original)||original!==staged)return
  const {mode:_,editId,...snapshot}=original
  const m=editId?snapshot:add(snapshot,true)
  if(!m)return
  if(raw){close();refresh();toast('已放入收集箱');$('#toast').insertAdjacentHTML('beforeend',B('inbox','查看'));return}
  const category=$('#rfKind').value.trim()
  if(!q){
   const copy={...m,id:trailId(),kind:'refined',title,text:text||'原书框选',i,topic:topics[i]?.id,original:m.text,category}
   close();refresh()
   notebook.compile([copy])
   return
  }
  const id=editId||trailId(),solution=$('#rfSolution').value.trim()
  const card={id,imageId:m.imageId,title,stem:text||'请根据原图作答',type:category||'自选题',difficulty:'自选',source:'我的收题',topics:topics[i]?[i]:[],page:m.page,
   hint:$('#rfHint').value.trim(),steps:solution?[{text:solution,i,page:m.page}]:[]}
  if(!write({questions:editId?data.questions.map(q=>q.id===editId?card:q):[card,...data.questions],items:data.items.map(x=>x.id===m.id?{...x,questionId:id}:x)}))return
  close();if(editId){render();toast('已更新题目')}else practice.open(id)
 }
 async function refine(){
  if(processing)return
  if(!auth){say('未连接 AI。可直接手动保存，或先收集后从 AI 对话登录。');return}
  const m=staged,photo=image(m.imageId)
  if(m.text.length>4000)return say('请把原文缩短至 4000 字以内。')
  if(!confirm('将该选区的原图或文字、候选知识点名称发给华为云模型。识别结果需要你核对，继续吗？'))return
  const task=processing=new AbortController()
  const timer=setTimeout(()=>task.abort(),55000)
  say('正在处理选区…')
  const topicList=[...new Set([m.i,...topics.map((_,i)=>i)])].filter(i=>topics[i]).slice(0,80)
  try{
   const res=await fetch(auth.base+'/qa/refine',{method:'POST',headers:{Authorization:'Bearer '+auth.token,'Content-Type':'application/json'},
    body:JSON.stringify({mode:m.mode,text:m.text,image:photo||'',candidates:topicList.map(i=>({index:i,title:topicName(i).slice(0,150)}))}),signal:task.signal})
   if(!res.ok){
    const detail=(await res.json().catch(()=>({}))).detail
    if(res.status===503&&typeof detail==='string'&&detail.includes('MAAS_VISION_MODEL')){
     if(task===processing)say('AI 暂不可用，尚未配置视觉模型。可以先保留原图或手动填写。')
     return
    }
    throw Error()
   }
   const v=await res.json()
   if(task!==processing)return
   proposal={rfTitle:v.title,rfKind:v.category,rfBody:v.body,rfTopic:v.topic??'',rfHint:v.hint,rfSolution:v.solution}
   say('请对照原文核对建议。')
   $('#rfStatus').insertAdjacentHTML('beforeend',B('rfApply','填入建议')+'<div class="rfProposal">'+esc([v.title,v.category,topics[v.topic]?topicName(v.topic):'',v.body,v.hint,v.solution].filter(Boolean).join('\n'))+'</div>')
  }catch{if(task===processing)say('AI 暂不可用，请检查模型配置。原始材料和手动输入已保留。')}
  finally{clearTimeout(timer);if(task===processing)processing=null}
 }
 const actions={
  crop:()=>activeCrop?stop():crop(),stopCrop:stop,beginCrop:startWhenReady,
  inbox:()=>{archiveTab='inbox';go('archive')},
  collectText:()=>{add(current());selectedText=''},
  refineText:()=>process(current(),'note'),studyText:()=>process(current(),'question'),
  rfApply:()=>{
   if(!proposal)return
   for(const [id,value] of Object.entries(proposal))if($('#'+id))$('#'+id).value=value??''
   proposal=null
   say('建议已填入，确认内容后再保存。')
  },
  rfClose:close,rfAgain:()=>{close();crop()},rfToNote:()=>process(staged,'note'),rfToCard:()=>process(staged,'question'),
  rfCollect:()=>store('capture'),rfSave:()=>store(staged.mode),rfAI:refine,
  pickClip:id=>{
   if(checked.has(id))checked.delete(id);else checked.add(id)
   for(const el of document.querySelectorAll('[data-a=pickClip]'))if(el.dataset.id===id)el.setAttribute('aria-checked',checked.has(id))
   $('.inboxHead small').textContent=checked.size+' / '+data.items.length
   $('[data-a=toggleClips]').textContent=checked.size===data.items.length?'取消全选':'全选'
  },
  toggleClips:()=>{if(checked.size===data.items.length)checked.clear();else data.items.forEach(m=>checked.add(m.id));refresh()},
  compileClips:()=>{
   if(!checked.size)return toast('先选择想整理的材料')
   notebook.compile(data.items.filter(m=>checked.has(m.id)))
  },
  editClip:id=>process(find(id),'note'),
  editCard:id=>{
   const card=data.questions.find(q=>q.id===id)
   if(!card)return
   const m=data.items.find(x=>x.questionId===id&&x.kind!=='exercise')
   process(m||{id:trailId(),imageId:card.imageId,page:card.page,title:card.title,text:card.stem,i:card.topics[0]},'question')
   staged.editId=id
   $('.rfHead strong').textContent='编辑题目'
   $('#rfTitle').value=card.title
   $('#rfBody').value=card.stem
   $('#rfKind').value=card.type
   $('#rfHint').value=card.hint
   $('#rfTopic').value=card.topics[0]??''
   $('#rfSolution').value=card.steps.map(s=>s.text).join('\n')
  },
  makeCard:id=>{const m=find(id);if(m.questionId)practice.open(m.questionId);else process(m,'question')},
  removeClip:id=>{
   if(!confirm('从收集箱移出这条材料？已保存的笔记与题目不受影响。'))return
   if(write({...data,items:data.items.filter(m=>m.id!==id)})){checked.delete(id);refresh()}
  }
 }
 return {actions,init,add,process,html,stop,startWhenReady,image,picture,active:()=>!!activeCrop,count:()=>data.items.length,items:()=>data.items,
  questions:()=>data.questions.map(q=>({...q,image:image(q.imageId)}))}
})()
