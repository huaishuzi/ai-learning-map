// A note owns copies of its chosen excerpts. Changes to the reading history never edit it.
const notebook=(()=>{
 const sheet=document.getElementById('notebook')
 const key=storagePrefix(bookId)+'notebook.v1'
 const kinds={region:'原书框选',exercise:'练习',refined:'整理摘录',question:'最初的问题',answer:'我的作答',diagnosis:'诊断',correction:'更正',hint:'讲解',source:'阅读路径',check:'理解验证',quote:'原书摘录',highlight:'高亮',memo:'随手记',chat:'问答',topic:'知识点'}
 const bookName=()=>volumes.find(v=>v.id===bookId)?.title||activeBook.meta.book
 const date=at=>at?new Date(at).toLocaleDateString('zh-CN',{month:'short',day:'numeric'}):''
 function uniqueItems(items){
  const seen=new Set()
  return items.filter(m=>!seen.has(m.id)&&seen.add(m.id))
 }
 let files=[],draft,view,base,clip,excerpt,request,proposal,unsafe=false
 const copy=x=>JSON.parse(JSON.stringify(x))
 const byId=id=>files.find(n=>n.id===id)
 const lookup=id=>trails.find(t=>t.id===id)
 const uid=()=>trailId()
 const slot=i=>topics[i]?.id
 const index=m=>m.topic!=null?topics.findIndex(t=>t.id===m.topic):m.i
 const withTopic=m=>({...m,topic:m.topic??slot(m.i)})
 const blank=()=>({id:uid(),title:'',body:'',items:[],draft:true})
 const name=n=>n.title.trim()||'未命名笔记'
 const linkable=m=>Number.isInteger(m.page)&&m.page>0&&m.page<=pageCount
 const pageLabel=m=>linkable(m)?'PDF '+m.page:''
 const short=(s,max=56)=>s.length>max?s.slice(0,max)+'…':s
 const tip=s=>{const el=$('#nbStatus');if(el)el.textContent=s;else toast(s)}
 function storeFiles(next){
  try{
   if(unsafe)throw Error()
   localStorage.setItem(key,JSON.stringify(next))
   files=next
   return true
  }catch{tip('未保存，请先导出备份，并检查浏览器存储空间。');return false}
 }
 function put(n){
  const row={...n,updated:Date.now()}
  return storeFiles([copy(row),...files.filter(f=>f.id!==row.id)])
 }
 function init(){
  try{
   const saved=JSON.parse(localStorage.getItem(key)||'[]')
   if(!Array.isArray(saved)||saved.some(n=>!n?.id||typeof n.title!=='string'||!Array.isArray(n.items)))throw Error()
   files=saved
  }catch{unsafe=true;toast('暂时无法读取笔记，已保护原有数据。')}
  for(const [arr,write] of [[state.highlights,save],[state.memo,save],[historyList,persist]]){
   if(arr.some(m=>!m.id)){for(const m of arr)if(!m.id)m.id=uid();write()}
  }
  Object.assign(icons,{
   download:'M12 3v12m-5-5 5 5 5-5M4 15v4q0 2 2 2h12q2 0 2-2v-4',
   rise:'M6 15l6-6 6 6',bin:'M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
   sheet:'M6 3h12q2 0 2 2v14q0 2-2 2H6q-2 0-2-2V5q0-2 2-2M8 8h8M8 12h8M8 16h4'
  })
  window.addEventListener('pagehide',()=>{if(draft&&view.dirty)saveDraft()})
  window.addEventListener('resize',()=>{if(sheet.open)fitTitle()})
  window.addEventListener('storage',e=>{
   if(e.key!==key)return
   if(sheet.open){unsafe=true;tip('笔记已在其他标签页更改，请先导出再刷新。');return}
   try{files=JSON.parse(e.newValue||'[]');refresh()}catch{unsafe=true}
  })
  sheet.addEventListener('cancel',e=>{e.preventDefault();leave()})
  sheet.addEventListener('click',e=>{
   e.stopPropagation()
   const b=e.target.closest('[data-a]')
   if(b&&!b.disabled)actions[b.dataset.a]?.(b.dataset.id)
  })
  $('#content').addEventListener('pointerup',e=>{
   const p=e.target.closest('[data-reply]')
   if(!p)return
   setTimeout(()=>{
    const s=getSelection()
    if(!s.rangeCount||s.isCollapsed||!s.toString().trim()||!p.contains(s.anchorNode)||!p.contains(s.focusNode))return
    const r=historyList[+p.dataset.reply]
    if(!r?.summary||!p.isConnected)return
    excerpt={...fromReply(r),id:uid(),text:s.toString().trim()}
    const box=s.getRangeAt(0).getBoundingClientRect(),f=$('#float')
    f.innerHTML=B('collectPart','收集')+B('refinePart','AI 整理')+B('clipPart',icon('plus')+' 加入笔记')
    f.hidden=false;f.style.left=Math.max(6,Math.min(innerWidth-f.offsetWidth-8,box.left))+'px'
    f.style.top=Math.max(12,box.top-50)+'px'
   },0)
  })
  $('#content').addEventListener('scroll',()=>{if(panel==='chat')$('#float').hidden=true})
 }
 const fromReply=r=>({id:r.id,trail:r.trail,kind:'chat',chat:r.id,title:r.q,text:r.answer,page:r.page,i:r.i,at:r.at})
 const fromReader=(m,kind)=>({id:m.id,trail:m.trail,kind,title:topicName(guidePageTopic(m.page)),text:m.text,page:m.page,i:guidePageTopic(m.page),at:m.at})
 // Starter material is attributed to the textbook guide, never to the student's history.
 function textbook(){
  const list=topics.map((_,i)=>({id:'topic-'+i,kind:'topic',title:topicName(i),text:learnText(i),page:sourcePage(i),i,at:0}))
  const extra=[]
  for(const m of list){
   for(const [k,f] of Object.entries(lessonAt(m.i).focus||{})){
    if(f.page)extra.push({...m,id:m.id+'-'+k,page:f.page,title:f.title,text:f.hint})
   }
  }
  return [...extra,...list]
 }
 function materials(){
  return uniqueItems([
   ...draft.items,...collection.items(),...practice.materials(),
   ...files.flatMap(n=>n.items.filter(m=>m.kind==='quote'||m.kind==='chat')),
   ...trails.flatMap(t=>t.materials.map(m=>({...m,trail:t.id}))),
   ...state.highlights.map(m=>fromReader(m,'highlight')),
   ...state.memo.map(m=>fromReader(m,'memo')),
   ...historyList.filter(r=>r.summary&&r.answer).map(fromReply),...textbook()
  ]).sort((a,b)=>(b.at||0)-(a.at||0))
 }
 function list(){
  const rows=files.map(n=>B('openNotebook','<span>'+icon('sheet')+'</span><div><strong>'+esc(name(n))+'</strong><small>'+
   (n.draft?'草稿　·　':'')+date(n.updated)+'　·　'+n.items.length+' 条材料'+(n.body?'　·　'+esc(short(n.body,60)):'')+'</small></div>'+icon('right'),n.id,'nbFile')).join('')
  return rows+(state.memo.length?'<h3>随手记</h3>'+state.memo.map((m,j)=>row('memo',m.text,j,pageLabel(m))).join(''):'')||
   '<div class="empty">'+icon('sheet')+'<h2>我的笔记</h2><p>从探索记录、原书高亮和问答中挑选材料，写下自己的理解。</p>'+B('organize','整理第一篇笔记','','launch')+'</div>'
 }
 function explorations(){
  return trails.map((t,k)=>'<div class="nbTrail">'+B('resumeTrail','<span>'+esc(t.question)+'<small>PDF '+t.page+'　·　'+esc(t.visited.map(topicName).join(' → '))+'</small></span>'+icon('right'),k,'trailRow')+B('composeTrail',icon('pencil')+' 整理',t.id,'nbQuick')+'</div>').join('')
 }
 const indices=()=>[...new Set(files.flatMap(n=>n.items.map(index)).filter(i=>topics[i]))]
 function related(i){
  const rows=files.filter(n=>n.items.some(m=>index(m)===i)).map(n=>row('openNotebook',name(n),n.id,n.draft?'草稿':'查看')).join('')
  return '<h3>关联笔记</h3>'+rows+B('clipTopic',icon('plus')+' 收录这个知识点',i,'text')
 }
 const search=test=>files.filter(n=>test(n.title+' '+n.body)||n.items.some(m=>test(m.text))).map(n=>row('openNotebook',name(n),n.id,'整理笔记')).join('')
 function show(mode){
  sheet.className=mode
  if(!sheet.open)sheet.showModal()
 }
 function refresh(){
  if(screen==='archive')render()
  if(panel==='info')info()
  if($('#plane')&&personal)drawGraph()
 }
 function dismiss(){
  request?.abort();request=null;proposal=null;sheet.close();sheet.innerHTML=''
  draft=null;clip=null
 }
 function saveDraft(){
  const current=byId(draft.id)
  const original=current?.draft?current.original:current
  return put({...draft,draft:true,original})
 }
 function discard(){
  const prev=byId(draft.id)
  if(prev?.draft){
   const keep=files.filter(n=>n!==prev)
   if(!storeFiles(prev.original?[prev.original,...keep]:keep))return
  }
  dismiss();refresh();toast('已丢弃草稿')
 }
 function leave(){
  if(clip){dismiss();return}
  if(proposal){proposal=null;paint();return}
  if(view.dirty){
   if(!saveDraft())return
   dismiss();refresh();toast('已保留草稿 · 档案 / 笔记')
  }else dismiss()
 }
 function picker(item){
  document.querySelector('.nbBack')?.remove()
  clip=withTopic(item)
  selectedText='';getSelection()?.removeAllRanges()
  sheet.innerHTML='<div class="nbTop"><strong>加入笔记</strong>'+I('nbClose','close','取消')+'</div>'+
   '<blockquote>'+esc(short(item.text,115))+'</blockquote>'+B('nbClip',icon('plus')+' 新建草稿','','nbCreate')+
   (files.length?'<div class="nbPicks">'+files.map(n=>row('nbClip',name(n),n.id,n.draft?'草稿':date(n.updated))).join('')+'</div>':'')
  show('nbPicker')
 }
 function append(id){
  const n=copy(byId(id)||blank())
  if(!id)n.title=short(clip.title||clip.text,50)
  const previous=byId(id),dup=n.items.some(m=>m.id===clip.id)
  if(!dup){n.items.push(clip);if(!put(n))return}
  dismiss();refresh()
  const el=$('#toast')
  toast(dup?'已在笔记中':'已加入'+(id?'笔记':'草稿'))
  el.insertAdjacentHTML('beforeend',B('openNotebook','整理',n.id)+(dup?'':B('undoClip','撤销')))
  const current=byId(n.id)
  actions.undoClip=()=>{
   if(current!==byId(n.id))return
   if(storeFiles(previous?files.map(f=>f===current?previous:f):files.filter(f=>f!==current))){
    refresh();toast('已撤销')
   }
  }
  clearTimeout(timer);timer=setTimeout(()=>el.hidden=true,5000)
 }
 function compose(id,trail,read=false,example=false,incoming=null){
  document.querySelector('.nbBack')?.remove()
  const existing=byId(id)
  draft=copy(existing||blank())
  delete draft.original
  if(trail&&!existing){
   draft.title=short(trail.question,90)
   draft.trail=trail.id
   // Keep a compact starting set. Every choice can be changed before saving.
   const ms=trail.materials
   const wrong=ms.find(m=>m.kind==='answer'&&m.attempt?.correct===false)
   const picked=new Set([wrong||ms.find(m=>m.kind==='question'),ms.findLast(m=>m.kind==='diagnosis'),
    ms.findLast(m=>m.kind==='correction'),...ms.filter(m=>m.kind==='hint'&&m.page!==trail.page).slice(0,2),
    ms.findLast(m=>m.kind==='check')])
   draft.items=ms.filter(m=>picked.has(m)).map(m=>withTopic({...m,trail:trail.id}))
  }
  if(example){
   const root=trailTarget()
   draft.title=lessonAt(root).question||''
   const pages=[228,226,225,83,72,88]
   const sources=textbook().filter(m=>pages.includes(m.page)&&!m.id.endsWith('-attainment')&&(m.page!==228||m.i===root))
   sources.sort((a,b)=>pages.indexOf(a.page)-pages.indexOf(b.page))
   draft.items=sources.filter(m=>[228,225,83].includes(m.page)).map(withTopic)
   draft.example=sources.map(m=>m.id)
  }
  if(incoming){draft.items=incoming.map(withTopic);draft.title=short(incoming[0].title,80)}
  base=materials()
  view={tab:draft.trail&&lookup(draft.trail)?'trail':draft.example?'example':'all',query:'',preview:read,read,dirty:false,mobile:false}
  if(incoming){view.tab='inbox';view.dirty=true}
  $('#toast').hidden=true
  paint()
  show('nbLarge')
  fitTitle()
 }
 function collect(){
  const q=view.query.trim().toLowerCase()
  let items=base
  if(view.tab==='inbox')items=uniqueItems([...draft.items,...collection.items()])
  if(view.tab==='example')items=draft.example.map(id=>base.find(m=>m.id===id)).filter(Boolean)
  if(view.tab==='trail')items=base.filter(m=>m.trail===draft.trail).sort((a,b)=>a.at-b.at)
  return items.filter(m=>(!q||(m.title+m.text+(m.category||'')+pageLabel(m)).toLowerCase().includes(q))&&
   (['inbox','trail','all','example'].includes(view.tab)||view.tab===m.kind||view.tab==='pages'&&['quote','highlight','topic','region'].includes(m.kind)))
 }
 const selected=id=>draft.items.some(m=>m.id===id)
 function drawChoices(){
  const ms=collect()
  $('[data-a=nbSelectAll]').textContent=ms.length&&ms.every(m=>selected(m.id))?'取消全选':'全选'
  $('[data-a=nbSelectAll]').disabled=!ms.length
  $('#nbPool').innerHTML=ms.map(m=>'<button type="button" role="checkbox" aria-checked="'+selected(m.id)+'" class="nbChoice" data-a="nbPick" data-id="'+esc(m.id)+'"><i>'+icon('check')+'</i>'+
   '<span>'+collection.picture(m)+'<small>'+esc(m.kind==='question'?'探索':kinds[m.kind]||'材料')+(linkable(m)?'　·　'+pageLabel(m):'')+'</small><b>'+esc(short(m.title,64))+'</b><span>'+esc(m.text)+'</span></span></button>').join('')||
   '<p class="nbEmpty">'+(view.query?'没有符合的材料':'暂无材料。选中原书文字或回答，点击「加入笔记」。')+'</p>'
 }
 const tool=(a,k,label,id,disabled=false)=>'<button type="button" title="'+label+'" aria-label="'+label+'" data-a="'+a+'" data-id="'+esc(id)+'" '+(disabled?'disabled':'')+'>'+icon(k)+'</button>'
 function piece(m,j,items,preview){
  const control=preview?'':'<div class="nbOrder">'+tool('nbUp','rise','上移',m.id,j===0)+tool('nbDown','down','下移',m.id,j===items.length-1)+tool('nbDrop','close','移除材料',m.id)+'</div>'
  const h=m.group&&m.group!==items[j-1]?.group?'<h3>'+esc(m.group)+'</h3>':''
  const source=linkable(m)?B('nbSource',pageLabel(m)+icon('right'),m.id,'nbLink'):''
  return h+'<section class="nbPiece"><div class="nbMeta">'+esc(m.kind==='question'?'探索':kinds[m.kind]||'材料')+
   (m.chat?B('nbChat','原问答'+icon('right'),m.id,'nbLink'):'')+source+control+'</div>'+
   '<strong>'+esc(m.title)+'</strong>'+collection.picture(m)+'<p>'+renderRich(m.text)+'</p>'+
   (m.original&&m.original!==m.text?'<details><summary>核对原始文字</summary><p>'+esc(m.original)+'</p></details>':'')+
   (m.questionId?B('nbPractice','回到练习 '+icon('right'),m.questionId,'nbLink'):'')+'</section>'
 }
 function drawPaper(){
  const items=proposal?.items||draft.items
  $('#nbPaper').innerHTML=items.map((m,j)=>piece(m,j,items,view.preview||!!proposal)).join('')||
   (!view.preview?'<p class="nbEmpty">勾选材料后会显示在这里，也可以只写自己的理解。</p>':'')
  $('#nbCount').textContent=items.length+' 条已选'
  if($('.nbSwitch'))$('.nbSwitch').textContent=(view.mobile?'查看笔记':'选择材料')+' · '+items.length
 }
 function fitTitle(){
  const el=$('#nbTitle')
  if(el){el.style.height='auto';el.style.height=el.scrollHeight+'px'}
 }

 function paint(){
  const preview=view.preview||!!proposal
  const filters=[...(draft.example?[['example','本节知识点']]:[]),...(lookup(draft.trail)?[['trail','本次探索']]:[]),['inbox','收集箱'],['all','本书全部'],['pages','原书与知识点'],['chat','问答'],['memo','随手记'],['answer','作答'],['exercise','练习'],['diagnosis','诊断'],['check','验证']]
  const pool='<div class="nbLibrary"><div class="nbShelf"><select id="nbScope" aria-label="材料范围">'+filters.map(([k,v])=>
   '<option value="'+k+'" '+(view.tab===k?'selected':'')+'>'+v+'</option>').join('')+'</select>'+B('nbSelectAll','全选')+
   '</div><label class="nbSearch">'+icon('search')+'<input type="search" id="nbSearch" aria-label="搜索材料" placeholder="搜索材料或页码" value="'+esc(view.query)+'"></label><div id="nbPool"></div></div>'
  const top='<div class="nbTop">'+I('nbClose','close','关闭笔记')+'<strong>'+(proposal?'整理建议':view.read?'我的笔记':preview?'预览':'整理笔记')+'</strong><span id="nbCount"></span><div class="nbOps">'+
   (proposal?B('nbReject','不采用')+B('nbAccept','采用分组','','nbSave'):
   (view.read?I('nbDelete','bin','删除笔记'):I('nbDiscard','bin','丢弃草稿'))+I('nbExport','download','导出 Markdown')+
   (view.read?B('nbEdit',icon('pencil')+' 编辑','','nbSave'):B('nbPreview',preview?'继续编辑':'预览')+B('nbSave','保存','','nbSave')))+'</div></div>'
  const writing=preview?'<h2>'+esc(proposal?.title||name(draft))+'</h2>'+(draft.body.trim()?'<div class="nbBody"><small>我的理解</small><p>'+esc(draft.body)+'</p></div>':''):
   '<textarea id="nbTitle" rows="1" aria-label="笔记标题" placeholder="笔记标题" maxlength="160">'+esc(draft.title)+'</textarea>'+
   '<label class="nbBody"><small>我的理解</small><textarea rows="2" id="nbThought" placeholder="用自己的话写下，哪一步让你想通了？">'+esc(draft.body)+'</textarea></label>'
  sheet.innerHTML=top+'<div class="nbMiddle '+(preview?'nbReading':'')+(view.mobile?' nbSelecting':'')+'">'+
   (preview?'':pool)+'<div class="nbPage"><article><small class="nbBook">'+icon('book')+esc(bookName())+'</small>'+writing+'<div id="nbPaper"></div></article></div></div>'+
   '<div class="nbFoot">'+(!preview?B('nbSwitch',view.mobile?'查看笔记':'选择材料','','nbSwitch'):'')+
   '<span id="nbStatus" role="status">'+(proposal?'仅调整分组、标题和顺序，材料原文不变':view.read?'保存在本机 · '+date(draft.updated):view.dirty?'尚未保存':'仅保存在此浏览器')+'</span>'+
   (!preview?B('nbAI',icon('spark')+' AI 整理'):'')+'</div>'
  if(!preview){
   $('#nbScope').onchange=e=>{view.tab=e.target.value;drawChoices();$('#nbPool').scrollTop=0}
   $('#nbSearch').oninput=e=>{view.query=e.target.value;drawChoices();$('#nbPool').scrollTop=0}
   $('#nbTitle').oninput=e=>{draft.title=e.target.value;fitTitle();dirty()}
   $('#nbThought').oninput=e=>{draft.body=e.target.value;dirty()}
   drawChoices()
  }
  drawPaper()
  fitTitle()
 }
 function dirty(){
  view.dirty=true
  tip('尚未保存')
  request?.abort();request=null
 }
 function redraw(){
  dirty()
  const ids=new Set(draft.items.map(m=>m.id))
  const choices=sheet.querySelectorAll('.nbChoice')
  let all=choices.length>0
  for(const c of choices){
   const checked=ids.has(c.dataset.id)
   if(!checked)all=false
   if(c.getAttribute('aria-checked')!==String(checked))c.setAttribute('aria-checked',checked)
  }
  $('[data-a=nbSelectAll]').textContent=all?'取消全选':'全选'
  drawPaper()
 }
 function change(id,step){
  const items=draft.items,k=items.findIndex(m=>m.id===id)
  if(k<0||k+step<0||k+step>=items.length)return
  const [m]=items.splice(k,1)
  if(step)items.splice(k+step,0,m)
  redraw()
  if(step){
   const moved=sheet.querySelectorAll('.nbPiece')[k+step]
   moved.scrollIntoView({block:'nearest'})
   moved.querySelector(step>0?'[data-a=nbDown]':'[data-a=nbUp]')?.focus({preventScroll:true})
  }
 }
 function commit(){
  if(!draft.items.length&&!draft.body.trim())return tip('请勾选材料或写下自己的理解')
  const n={...draft,title:draft.title.trim()||short(draft.items[0]?.title||draft.body,46),draft:false}
  if(!put(n))return
  dismiss();refresh();toast('已保存到「档案 · 笔记」')
  $('#toast').insertAdjacentHTML('beforeend',B('openNotebook','查看',n.id))
 }
 function download(){
  const lines=['# '+name(draft),'',bookName(),'']
  if(draft.body.trim())lines.push('## 我的理解','',draft.body,'')
  draft.items.forEach((m,j)=>{
   if(m.group&&m.group!==draft.items[j-1]?.group)lines.push('## '+m.group,'')
   if(m.imageId&&collection.image(m.imageId))lines.push('![原始框选]('+collection.image(m.imageId)+')','')
   lines.push('### '+m.title,'',kinds[m.kind]+'  '+pageLabel(m),'',m.text,'')
   if(m.original&&m.original!==m.text)lines.push('原始文字','',m.original,'')
  })
  const url=URL.createObjectURL(new Blob([lines.join('\n')],{type:'text/markdown;charset=utf-8'}))
  const a=document.createElement('a');a.href=url;a.download=short(name(draft),70).replace(/[\\/:*?"<>|\r\n]/g,'_')+'.md'
  a.click();setTimeout(()=>URL.revokeObjectURL(url),3000);tip('已导出 Markdown')
 }
 async function organizeAI(){
  if(request)return
  const items=draft.items.map(({id,title,text})=>({id,title:title.slice(0,120),text}))
  if(items.some(m=>!m.text.trim()))return tip('原图需先在收集箱提炼成文字，或直接手动整理。')
  if(!items.length)return tip('请先选择材料')
  if(!auth)return tip('请先在 AI 对话中连接后端，手动整理仍可使用。')
  if(items.length>20||items.some(m=>m.text.length>2000))return tip('一次最多 20 条，每条不超过 2000 字。')
  if(!confirm('将所选材料发送至华为云 MaaS 获取标题与分组建议。不会发送「我的理解」。继续吗？'))return
  const pending=request=new AbortController()
  const timeout=setTimeout(()=>pending.abort(),55000)
  tip('正在整理所选材料…')
  try{
   const res=await fetch(auth.base+'/qa/organize',{method:'POST',headers:{Authorization:'Bearer '+auth.token,'Content-Type':'application/json'},body:JSON.stringify({items}),signal:pending.signal})
   if(!res.ok)throw Error()
   const data=await res.json()
   if(request!==pending)return
   const order=data.groups.flatMap(g=>g.ids.map(id=>({...draft.items.find(m=>m.id===id),group:g.heading})))
   if(order.length!==items.length||order.some(m=>!m.id)||uniqueItems(order).length!==items.length)throw Error()
   proposal={title:data.title,items:order}
   paint()
  }catch{if(request===pending)tip('AI 暂不可用，选材和文字已保留。')}
  finally{clearTimeout(timeout);if(request===pending)request=null}
 }
 function origin(id,chatMode=false){
  const m=draft.items.find(x=>x.id===id)
  const r=historyList.findIndex(x=>x.id===m.chat)
  if(chatMode?r<0:!linkable(m))return tip('来源不可用，已保留摘录。')
  const n=draft,prevView=view,prevBase=base,scroll=$('.nbPage').scrollTop,savedPage=state.page,savedRatio=state.ratio||0
  request?.abort();request=null;proposal=null
  if(view.dirty&&!saveDraft())return
  dismiss()
  if(chatMode)record(r)
  else {closeSide();movePage(m.page,false,m.ratio||0,0,{peek:true})}
  const back=document.createElement('button')
  back.className='nbBack';back.innerHTML=icon('left')+' 返回笔记'
  document.querySelector('.nbBack')?.remove()
  document.body.appendChild(back)
  back.onclick=()=>{
   back.remove()
   if(!chatMode){pageNum=savedPage;scrollYratio=savedRatio;focusId=pageTopic(savedPage);peekOrigin=null}
   draft=n;view=prevView;base=prevBase
   paint();show('nbLarge');fitTitle()
   $('.nbPage').scrollTop=scroll
  }
 }
 function startExample(){
  const i=trailTarget()
  if(topicName(i)==='积分上限函数'&&lessonAt(i).page===228)compose(null,null,false,true)
  else compose()
 }
 const actions={
  notebookExample:startExample,
  organize:()=>compose(),
  noteShelf:()=>{archiveTab='memo';go('archive')},
  composeTrail:id=>compose(files.find(n=>n.trail===id)?.id,lookup(id)),
  openNotebook:id=>compose(id,null,!byId(id)?.draft),
  collectPart:()=>{if(excerpt)collection.add(excerpt)},
  refinePart:()=>{if(excerpt)collection.process(excerpt,'note')},
  collectReply:j=>collection.add(fromReply(historyList[j])),
  nbPractice:id=>{if(view.dirty&&!saveDraft())return;dismiss();practice.open(id)},
  clipBook:()=>{if(selectedText)picker({...fromReader({id:uid(),page:pageNum,trail:trailOnPage(pageNum),text:noteSelection||selectedText,at:Date.now()},'quote'),ratio:scrollYratio})},
  clipAnswer:j=>picker(fromReply(historyList[j])),
  clipPart:()=>{if(excerpt)picker(excerpt)},
  clipHighlight:j=>picker(fromReader(state.highlights[j],'highlight')),
  clipMemo:j=>picker(fromReader(state.memo[j],'memo')),
  clipTopic:k=>picker({id:'topic-'+k,kind:'topic',title:topicName(+k),text:learnText(+k),page:sourcePage(+k),i:+k,at:Date.now()}),
  nbClose:leave,nbClip:append,nbSave:commit,nbExport:download,nbAI:organizeAI,
  nbPick:id=>{
   if(selected(id))draft.items=draft.items.filter(m=>m.id!==id)
   else draft.items.push(withTopic(base.find(m=>m.id===id)))
   redraw()
   // Keep the selected row under the pointer when the preview grows.
   if(selected(id)&&!view.mobile)$('#nbPaper').lastElementChild?.scrollIntoView({block:'nearest'})
  },
  nbSelectAll:()=>{
   const ms=collect()
   draft.items=ms.every(m=>selected(m.id))?draft.items.filter(m=>!ms.some(v=>v.id===m.id)):uniqueItems([...draft.items,...ms.filter(m=>!selected(m.id)).map(withTopic)])
   redraw()
  },
  nbSwitch:()=>{
   view.mobile=!view.mobile
   $('.nbMiddle').classList.toggle('nbSelecting',view.mobile)
   $('.nbSwitch').textContent=(view.mobile?'查看笔记':'选择材料')+' · '+draft.items.length
   fitTitle()
  },
  nbPreview:()=>{view.preview=!view.preview;view.mobile=false;paint()},
  nbEdit:()=>{view.read=false;view.preview=false;paint()},
  nbDiscard:()=>{if(confirm('丢弃这次修改？已保存的笔记、问答和原书都会保留。'))discard()},
  nbDelete:()=>{
   if(confirm('删除这篇笔记？原书、问答和探索记录都会保留。')&&storeFiles(files.filter(n=>n.id!==draft.id))){dismiss();refresh();toast('笔记已删除')}
  },
  nbUp:id=>change(id,-1),nbDown:id=>change(id,1),nbDrop:id=>change(id,0),
  nbSource:id=>origin(id),nbChat:id=>origin(id,true),
  nbAccept:()=>{Object.assign(draft,proposal);proposal=null;dirty();paint()},
  nbReject:()=>{proposal=null;paint()}
 }
 return {init,actions,related,list,explorations,indices,search,attachments:()=>files.flatMap(n=>[...n.items,...n.original?.items||[]]),compile:items=>compose(null,null,false,false,items)}
})()
