// Book-scoped practice history. Only a learner-confirmed gap affects the map.
const practice=(()=>{
 const labels={all:'全部',due:'到期复习',wrong:'错题',star:'收藏',draft:'草稿'}
 const results=['答错了','不熟练','已掌握']
 const delay=[10,1440,4320], when=['10 分钟','明天','3 天后']
 const filters={type:'题型',topics:'知识点',difficulty:'难度',source:'来源'}
 const key='practice.v1'
 let db,bank=[],group='all',criteria={},current='',queue=[],attempt={},pen=false
 function load(){
  bank=getPracticeBank()
  if(db)return
  try{db=JSON.parse(localStorageSafe(key))}catch{}
  if(!db||!db.rows)db={rows:{}}
 }
 const infoFor=q=>db.rows[q.id]||{}
 const edit=q=>db.rows[q.id]??={history:[],ink:[],text:''}
 function saveBank(){
  try{localStorage.setItem(storagePrefix(bookId)+key,JSON.stringify(db));return true}
  catch{toast('浏览器空间不足，练习数据暂未保存。');return false}
 }
 const latest=q=>infoFor(q).history?.at(-1)
 const status=q=>results[latest(q)?.score]||'未练习'
 const due=q=>infoFor(q).next<=Date.now()
 function matches(q,type){
  const rec=infoFor(q)
  return type==='all'||type==='due'&&due(q)||type==='wrong'&&latest(q)?.score===0||
   type==='star'&&rec.star||type==='draft'&&(rec.text?.trim()||rec.ink?.length)
 }
 const filtered=()=>bank.filter(q=>matches(q,group)&&Object.entries(criteria).every(([k,v])=>
  !v||(k==='topics'?listTopics(q).includes(+v):q[k]===v)))
 // Keep history entries small. Drafts, strokes and review dates stay in the book's own store.
 function snapshot(){
  return {group,criteria:{...criteria},current,queue:current?[...queue]:[],
   attempt:current?{...attempt}:{},pen:!!current&&pen}
 }
 function restore(view){
  load()
  group=Object.hasOwn(labels,view?.group)?view.group:'all'
  criteria={...view?.criteria}
  const ids=new Set(bank.map(q=>q.id))
  current=ids.has(view?.current)?view.current:''
  queue=current&&Array.isArray(view.queue)?view.queue.filter(id=>ids.has(id)):[]
  if(current&&!queue.includes(current))queue=[current]
  pen=!!current&&!!view.pen
  attempt=current?{...view.attempt}:{}
  const saved=attempt.recorded&&db.rows[current]?.history.find(a=>a.time===attempt.time)
  if(saved){
   attempt.grade=saved.score
   if(attempt.gap!==saved.gap)attempt.gap=saved.gap
  }
 }
 // Pair recent difficulties with unseen variants before filling with due work.
 function reviewSet(visible){
  const weak=visible.filter(q=>latest(q)?.score<2).sort((a,b)=>latest(a).score-latest(b).score||infoFor(a).next-infoFor(b).next)
  const scheduled=visible.filter(due).sort((a,b)=>infoFor(a).next-infoFor(b).next)
  const batch=new Set()
  for(const q of weak){
   batch.add(q.id)
   const variant=visible.find(v=>v.type===q.type&&!batch.has(v.id)&&!latest(v))
   if(variant)batch.add(variant.id)
   if(batch.size>=6)break
  }
  for(const q of [...scheduled,...weak])batch.add(q.id)
  return [...batch].slice(0,10)
 }
 const star=q=>'<button data-a="pracStar" class="pcStar" data-id="'+esc(q.id)+'" aria-pressed="'+!!infoFor(q).star+'" aria-label="收藏">'+icon('star')+'</button>'
 const option=(k,v,label)=>'<option value="'+esc(v)+'" '+(criteria[k]===v?'selected':'')+'>'+esc(label)+'</option>'
 function select(k){
  const options=[...new Set(bank.flatMap(q=>k==='topics'?listTopics(q):q[k]??[]))]
  return '<select aria-label="'+filters[k]+'" data-filter="'+k+'">'+option(k,'','全部'+filters[k])+
   options.map(v=>option(k,String(v),k==='topics'?topicName(v):v)).join('')+'</select>'
 }
 function catalog(){
  const visible=filtered()
  const done=bank.filter(latest).length,reviewCount=reviewSet(visible).length
  const resume=bank.find(q=>q.id===db.last)
  return '<div class="pcHead"><div><h1>练习</h1><small>'+esc(volumes.find(v=>v.id===bookId)?.title||'')+'　·　已练 '+done+' / '+bank.length+'</small></div>'+
   B('inbox','收集箱')+(resume?B('pracOpen','继续练习 '+icon('arrow'),resume.id,'pcPrimary'):'')+'</div>'+
   (bank.length?'<div class="pcProgress"><span style="width:'+100*done/bank.length+'%"></span></div>': '')+
   '<div class="pcTabs">'+Object.entries(labels).map(([k,v])=>B('pracGroup',v+' <small>'+bank.filter(q=>matches(q,k)).length+'</small>',k,k===group?'pcOn':'')).join('')+'</div>'+
   '<div class="pcLine"><div class="pcFilters">'+Object.keys(filters).map(select).join('')+
   (Object.values(criteria).some(Boolean)?B('pracReset','重置'):'')+'</div>'+
   '<div class="pcFlex">'+(visible.length?B('pracRandom','随机 '+Math.min(10,visible.length)+' 题','',reviewCount?'':'pcPrimary'):'')+
   (reviewCount?B('pracReview','期末混练 '+reviewCount+' 题','','pcPrimary'):'')+'</div></div>'+
   '<div class="pcList">'+(visible.map((q,j)=>'<div class="pcRow">'+B('pracOpen','<b class="pcIndex">'+String(j+1).padStart(2,'0')+'</b>'+
    '<span>'+esc(q.title)+'<small>'+esc([q.type,q.difficulty,q.source].filter(Boolean).join('　·　'))+'</small></span>'+
    '<small>'+(due(q)?'待复习':status(q))+'</small>'+icon('right'),q.id,'pcTitle')+star(q)+'</div>').join('')||
    '<div class="pcEmpty">'+(bank.length?'暂无符合条件的题目'+B('pracReset','查看全部'): '本书暂无练习。可以从教材框选一道题加入题库。'+B('reader','打开教材','','pcPrimary')+(volumes.some(v=>v.id===calculusId)?B('calcPractice','体验微积分题库 '+icon('arrow')):B('shelf','切换书籍')))+'</div>')+'</div>'
 }
 const objective=q=>Number.isInteger(q.correct)&&!!q.choices?.length
 const ref=(page,label='原书')=>Number.isInteger(page)&&page>0&&page<=pageCount?B('pracPage',icon('book')+label+' '+page,page):''
 const listTopics=q=>[...new Set([...(q.topics||[]),...(q.steps||[]).map(s=>s.i)])].filter(i=>topics[i])
 const stepLink=(s,j)=>'<div class="pcStep"><small>'+String(j+1).padStart(2,'0')+'</small><p>'+esc(s.text)+'</p>'+
  '<button type="button" title="收集这一步" aria-label="收集第 '+(j+1)+' 步" data-a="pracClip" data-id="'+j+'">'+icon('plus')+'</button></div>'+
  '<div class="pcFlex">'+(topics[s.i]?B('topic',icon('network')+esc(topicName(s.i)),s.i):'')+ref(s.page)+'</div>'
 function review(q){
  const {choice,grade}=attempt
  const answered=choice!=null&&objective(q)
  const correct=answered&&q.correct===choice
  const caption=answered?(correct?'回答正确':'这次没有答对'):(choice!=null?'我的选择 '+String.fromCharCode(65+choice):'对照解析，给自己一次反馈')
  return '<section class="pcSolutions"><h2>'+caption+'</h2>'+
   (objective(q)?'<p>参考答案　'+String.fromCharCode(65+q.correct)+'　'+esc(q.choices[q.correct])+'</p>':'')+
   ((q.steps||[]).map(stepLink).join('')||'<p>这道题暂无分步解析。可回看原书，自行核对。</p>')+
   (q.alternative?'<details'+(attempt.alternative?' open':'')+'><summary>另一种解法</summary><p>'+esc(q.alternative)+'</p>'+B('pracClip',icon('plus')+' 收集另一种解法','alt')+'</details>':'')+
   (listTopics(q).length?'<h3>卡在哪一步？可选一个知识点，标在我的地图上。</h3><div class="pcFlex">'+
    listTopics(q).map(i=>B('pracGap',(attempt.gap===i?'✓ ':'')+esc(topicName(i)),i,attempt.gap===i?'pcChosen':'')).join('')+
    (attempt.gap!=null?B('topic',icon('network')+' 查看地图',attempt.gap):'')+'</div>':'')+
   '<h3>自评与下次复习</h3><div class="pcRate">'+results.map((v,k)=>B('pracRate',v+' <small>'+when[k]+'</small>',k,k===grade?'pcSelected':'')).join('')+'</div>'+
   (grade!=null?'<small role="status">已记录 · '+(when[grade]==='明天'?'明天':when[grade]+'后')+'复习</small>':'')+'</section>'
 }
 const number=()=>queue.indexOf(current)
 function exercise(q){
  const r=infoFor(q)
  const btn=(step,label)=>queue[number()+step]?B('pracMove',label,step):''
  return '<div class="pcNav">'+B('pracBack',icon('left')+' 题库')+'<small>第 '+(number()+1)+' / '+queue.length+' 题</small><div class="pcFlex">'+
   btn(-1,'上一题')+btn(1,'下一题')+star(q)+'</div></div><div class="pcPaper">'+
   '<div class="pcLine"><small>'+esc([q.source,q.type,q.difficulty].filter(Boolean).join('　·　'))+'</small>'+(q.source==='我的收题'?B('editCard',icon('pencil')+' 编辑',q.id):B('pracClip',icon('plus')+' 收集题干','stem'))+'</div>'+
   '<h2>'+esc(q.title)+'</h2>'+(q.image?'<img src="'+esc(q.image)+'" alt="收集的原题">':'')+
   '<p class="pcStem">'+esc(q.stem||'')+'</p>'+
   (q.choices?.length?'<div class="pcChoice">'+q.choices.map((v,k)=>'<button data-a="pracChoice" data-id="'+k+'" aria-pressed="'+(k===attempt.choice)+'" '+(attempt.reveal?'disabled':'')+'><b>'+String.fromCharCode(65+k)+'</b>'+esc(v)+'</button>').join('')+'</div>':'')+
   '<div class="pcLine pcTools"><div class="pcFlex">'+B('pracText','打字','',!pen?'pcOn':'')+B('pracPen',icon('pencil')+' 手写','',pen?'pcOn':'')+
   (pen?B('pracUndo','撤销'):'')+'</div><small id="pcStatus">'+(r.text||r.ink?.length?'已有草稿':'草稿自动保存')+'</small>'+B('pracClear','清空')+'</div>'+
   '<div class="pcDraft">'+(pen?'<canvas id="pcInk" aria-label="手写草稿"></canvas>':'<textarea id="pcText" placeholder="写下你的思路…" aria-label="答题草稿" maxlength="3500">'+esc(r.text||'')+'</textarea>')+'</div>'+
   (attempt.hint?'<p class="pcBanner">'+esc(q.hint)+'</p>':'')+
   '<div class="pcActions"><div class="pcFlex">'+(q.hint&&!attempt.hint&&!attempt.reveal?B('pracHint','提示'):'')+ref(q.page)+B('pracChat',icon('spark')+' AI 讨论')+'</div>'+
   (!attempt.reveal?B('pracReveal',attempt.choice==null?'查看解析':'核对答案','','pcPrimary'):B('pracSimilar','练同类题','','pcPrimary'))+'</div>'+
   (attempt.reveal?review(q)+'<div class="pcActions">'+B('pracRetry','重新练习')+
    (queue[number()+1]?B('pracMove','下一题 '+icon('arrow'),1,'pcPrimary'):B('pracBack','回到题库','','pcPrimary'))+'</div>':'')+'</div>'
 }
 function html(){
  load()
  const q=bank.find(q=>q.id===current)
  if(!q)current=''
  return '<div class="wrap practice">'+(q?exercise(q):catalog())+'</div>'
 }
 function autosave(){
  const saved=saveBank()
  const label=$('#pcStatus')
  if(label)label.textContent=saved?'草稿已保存':'草稿暂未保存'
 }
 // Stroke coordinates are independent of display resolution; cap size per question.
 function canvasDraft(c,r){
  c.width=1400;c.height=700
  const ctx=c.getContext('2d')
  ctx.strokeStyle='#253d52';ctx.lineWidth=3;ctx.lineJoin='round';ctx.lineCap='round'
  function line(a,b){
   ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.stroke()
  }
  let used=0,path,pid
  for(const stroke of r.ink){
   used+=stroke.length
   stroke.forEach((pt,i)=>line(stroke[i-1]||pt,pt))
  }
  function draw(e){
   if(!path||pid!==e.pointerId||used>=2000)return
   const box=c.getBoundingClientRect()
   const pt=[Math.round((e.clientX-box.left)*c.width/box.width),Math.round((e.clientY-box.top)*c.height/box.height)]
   const last=path.at(-1)
   if(last&&Math.hypot(last[0]-pt[0],last[1]-pt[1])<3)return
   line(last||pt,pt);path.push(pt);used++
   if(used===2000)toast('本题手写空间已满，可撤销或切换打字。')
  }
  c.onpointerdown=e=>{
   if(path)return
   if(used>=2000)return toast('本题手写空间已满，可撤销或切换打字。')
   pid=e.pointerId;c.setPointerCapture(pid)
   path=[];r.ink.push(path);draw(e)
  }
  c.onpointermove=draw
  c.onlostpointercapture=e=>{if(path&&pid===e.pointerId){path=null;autosave()}}
 }
 function bind(){
  if(screen!=='practice')return
  document.querySelectorAll('.pcFilters select').forEach(s=>s.onchange=()=>{criteria[s.dataset.filter]=s.value;render()})
  const q=bank.find(q=>q.id===current)
  if(!q)return
  const r=edit(q)
  const more=$('.pcSolutions details'),view=attempt
  if(more)more.ontoggle=()=>{view.alternative=more.open}
  if($('#pcText'))$('#pcText').oninput=e=>{r.text=e.target.value;autosave()}
  if($('#pcInk'))canvasDraft($('#pcInk'),r)
 }

 function issue(r){
  const a=r.history.at(-1)
  return a?.gap!=null&&a.score!==2?a.gap:null
 }
 function issues(){
  load()
  return [...new Set(bank.map(q=>db.rows[q.id]?issue(infoFor(q)):null).filter(i=>topics[i]))]
 }
 function visited(){
  load()
  return [...new Set(bank.flatMap(q=>(infoFor(q).history||[]).map(a=>a.gap)).filter(i=>topics[i]))]
 }
 function forTopic(i){
  load()
  const qs=bank.filter(q=>listTopics(q).includes(i))
  const types=[...new Set(qs.map(q=>q.type))]
  return qs.length?'<h3>关联题型 · '+qs.length+' 题</h3>'+types.map(type=>{
   const subset=qs.filter(q=>q.type===type)
   const n=subset.filter(q=>db.rows[q.id]&&issue(infoFor(q))===i).length
   return row('pracTopic',type,JSON.stringify([i,type]),(n?n+' 题待补学 · ':'')+subset.length+' 题')
  }).join(''):''
 }
 function enter(id,ids=queue){
  const q=bank.find(q=>q.id===id)
  if(!q)return toast('暂时找不到这道题')
  queue=ids;current=id;attempt={}
  const r=infoFor(q)
  pen=!!(r.ink?.length&&!r.text)
  db.last=id;saveBank()
  go('practice')
 }
 function open(id){
  load()
  const ids=filtered().map(q=>q.id)
  enter(id,ids.includes(id)?ids:bank.map(q=>q.id))
 }
 function redraw(){
  const y=$('#surface').scrollTop
  render()
  $('#surface').scrollTop=y
 }
 function recordPractice(q,score){
  const r=edit(q)
  const time=attempt.recorded?attempt.time:Math.max(Date.now(),(latest(q)?.time||0)+1)
  const item={time,score,choice:attempt.choice,hint:!!attempt.hint,gap:attempt.gap,
   checked:objective(q)&&attempt.choice!=null?attempt.choice===q.correct:null}
  // Back/forward can revisit an older attempt after this question has been retried.
  if(attempt.recorded){
   const index=r.history.findIndex(a=>a.time===time)
   if(index<0)return toast('这次作答已超出保留范围，请重新练习')
   r.history[index]=item
  }else{
   r.history=r.history.slice(-39);r.history.push(item)
   attempt.recorded=true;attempt.time=time
  }
  attempt.grade=score
  if(latest(q)===item)r.next=time+delay[score]*60000
  saveBank()
 }
 function materials(){
  load()
  return bank.flatMap(q=>(infoFor(q).history||[]).map(a=>{
   const result=a.checked==null?'':('我的选择 '+String.fromCharCode(65+a.choice)+' · '+q.choices[a.choice]+(a.checked?'（正确）':'（错误）'))
   const text=[q.stem,result,a.hint?'使用了提示':'',a.gap!=null?'卡在 '+topicName(a.gap):'',results[a.score]].filter(Boolean).join('\n')
   return {id:'attempt-'+q.id+'-'+a.time,at:a.time,kind:'exercise',title:q.title,text,page:q.page,i:a.gap??q.topics?.[0],imageId:q.imageId,questionId:q.id}
  }))
 }
 const active=()=>bank.find(q=>q.id===current)
 const actions={
  calcPractice:()=>openVolume(volumes.findIndex(v=>v.id===calculusId),'practice'),
  pracBack:()=>{current='';render()},
  pracOpen:open,
  pracPage:p=>{closeSide();movePage(+p)},
  pracMove:step=>enter(queue[number()+Number(step)]),
  pracRetry:()=>enter(current),
  pracGroup:k=>{group=k;render()},
  pracReset:()=>{criteria={};group='all';render()},
  pracStar:id=>{
   const r=edit(bank.find(q=>q.id===id))
   r.star=!r.star;saveBank();redraw()
  },
  pracReview:()=>{
   const batch=reviewSet(filtered())
   if(batch.length)enter(batch[0],batch)
   toast('按当前筛选，优先复习薄弱题、同类新题与到期题')
  },
  pracRandom:()=>{
   const ids=filtered().map(q=>q.id)
   for(let i=ids.length-1;i>0;i--){
    const j=Math.floor(Math.random()*(i+1))
    ;[ids[i],ids[j]]=[ids[j],ids[i]]
   }
   enter(ids[0],ids.slice(0,10))
  },
  pracSimilar:()=>{
   const ids=bank.filter(q=>q.type===active().type&&q.id!==current).map(q=>q.id)
   if(!ids.length)return toast('本书暂无其他同类题')
   const next=ids.find(id=>!db.rows[id]?.history.length)??ids[0]
   enter(next,[next,...ids.filter(id=>id!==next),current])
  },
  pracTopic:id=>{
   const [i,t]=JSON.parse(id)
   load()
   criteria={type:t,topics:String(i)}
   group='all'
   const rank=q=>latest(q)?.gap===i&&latest(q).score<2?0:latest(q)?2:1
   const qs=bank.filter(q=>listTopics(q).includes(i)&&q.type===t).sort((a,b)=>rank(a)-rank(b))
   if(qs.length)enter(qs[0].id,qs.map(q=>q.id))
  },
  pracChoice:k=>{if(!attempt.reveal){attempt.choice=Number(k);redraw()}},
  pracHint:()=>{attempt.hint=true;redraw()},
  pracReveal:()=>{
   const q=active()
   attempt.reveal=true
   if(objective(q)&&attempt.choice!=null)recordPractice(q,attempt.choice===q.correct?attempt.hint?1:2:0)
   redraw()
   $('.pcSolutions').scrollIntoView({block:'start'})
  },
  pracRate:k=>{recordPractice(active(),Number(k));redraw()},
  pracGap:i=>{
   attempt.gap=+i===attempt.gap?null:+i
   recordPractice(active(),attempt.gap!=null?(attempt.grade===0?0:1):attempt.grade??1)
   redraw()
  },
  pracPen:()=>{pen=true;redraw()},
  pracText:()=>{pen=false;redraw()},
  pracUndo:()=>{edit(active()).ink.pop();saveBank();redraw()},
  pracClear:()=>{
   if(!confirm('清空当前'+(pen?'手写':'文字')+'草稿？'))return
   const r=edit(active())
   if(pen)r.ink=[]
   else r.text=''
   saveBank();redraw()
  },
  pracClip:j=>{
   const q=active(),s=q.steps?.[+j]
   const text=j==='stem'?[q.stem,...(q.choices||[])].join('\n'):j==='alt'?q.alternative:s.text
   collection.add({imageId:j==='stem'?q.imageId:undefined,kind:'exercise',title:q.title,text:text||q.title,page:s?.page??q.page,i:s?.i??q.topics?.[0],questionId:q.id})
  },
  pracChat:()=>{
   const q=active()
   if(q.topics?.length)focusId=q.topics[0]
   chat()
   askBox.value=('请给我解题思路。\n'+[q.title,q.stem,...(q.choices||[]),infoFor(q).text].filter(Boolean).join('\n')).slice(0,1100)
   askBox.focus()
  }
 }
 return {html,bind,actions,forTopic,issues,visited,open,materials,snapshot,restore}
})()
