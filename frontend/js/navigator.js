// One trail per question. Persist the page and scroll position at every detour.
const trailId=()=>globalThis.crypto?.randomUUID?.()||Date.now().toString(36)+'-'+Math.random().toString(36).slice(2)
const trailMaterials=new Set(['question','answer','diagnosis','correction','source','hint','check'])
const isTrailStep=s=>Number.isInteger(s?.i)&&!!topics[s.i]&&Number.isInteger(s.page)&&s.page>=1&&s.page<=pageCount
const isTrail=t=>typeof t?.question==='string'&&Array.isArray(t.stack)&&t.stack.length&&t.stack.every(s=>isTrailStep(s)
 &&(!s.dialog||Array.isArray(s.dialog.turns))&&(!s.cloud||Array.isArray(s.cloud.quiz)))
 &&Array.isArray(t.visited)&&Array.isArray(t.events)&&t.events.every(e=>e&&Number.isInteger(e.i))
function captureMaterial(t,s,kind,title,text,at=Date.now()){
 const material={id:trailId(),kind,title,text,i:s.i,topic:topics[s.i]?.id,page:s.page,at}
 t.materials.push(material)
 return material
}
let trailKey='trails'
function loadTrails(){
 let items
 try{items=JSON.parse(localStorageSafe(trailKey)||'[]')}catch{items=null}
 // Never replace damaged storage. Keep readable entries in a separate recovery list.
 if(!Array.isArray(items)||!items.every(isTrail)){
  trailKey='trails.recovery'
  const backup=localStorageSafe(trailKey)
  try{items=backup?JSON.parse(backup):items}catch{items=null}
  items=Array.isArray(items)?items.filter(isTrail):[]
 }
 let changed=false
 const ids=new Set()
 for(const t of items){
  if(typeof t.id!=='string'||!t.id||ids.has(t.id)){t.id=trailId();changed=true}
  ids.add(t.id)
  if(!Array.isArray(t.materials)){
   t.materials=[]
   if(t.question)captureMaterial(t,t.stack[0],'question','最初的问题',t.question,Number.isFinite(t.events[0]?.at)?t.events[0].at:0)
   changed=true
  }else{
   const valid=t.materials.filter(m=>isTrailStep(m)&&trailMaterials.has(m.kind)&&typeof m.title==='string'
    &&typeof m.text==='string'&&typeof m.id==='string'&&m.id&&Number.isFinite(m.at))
   if(valid.length!==t.materials.length){t.materials=valid;changed=true}
  }
 }
 if(changed)localStorageSafe(trailKey,JSON.stringify(items))
 return items
}
const trails=loadTrails()
const saveTrails=()=>localStorageSafe(trailKey,JSON.stringify(trails))
// Curated physical page numbers apply only to these editions.
const guidedBooks = new Set(['primer',
 '07098d21ea0f4ad6c42020ac562d2ca3a070265cd02572d68d09b447ab7438ee',
 '7911111c76c1dfa750b1c603437e369ce2d384c7dbd713939efa42497462314b',
 '9a2e4bfe2a4faaae9e180df0abf1959103b80a08689c8112f822e7464f9a2da0'])
const lessonAt = i => (guidedBooks.has(bookId)&&fieldNotes[topicName(i)]) || {}
const sourcePage = i => {
 const p = lessonAt(i).page
 return p && p <= pageCount ? p : byNum[topics[i].refs[0]].pdf_page
}
const learningStatus = i => {
 let latest
 for(const t of trails){
  const event=t.events.findLast(e=>e.i===i)
  if(event&&(!latest||event.at>latest.at))latest=event
 }
 return latest?.status || ''
}
const learnText = i => lessonAt(i).hint || topics[i].summary ||
 library.find(r=>r[0]===i)?.[3] || '在原文中找出这个概念的定义和使用条件。关键词：'+topics[i].keywords
const trailTarget = () => topics.findIndex((t,i)=>lessonAt(i).question)
const guidePageTopic = p => {
 const i = topics.findIndex((t,i)=>lessonAt(i).page===p && lessonAt(i).question)
 return i<0?pageTopic(p):i
}
function reasonFor(i,k){
 const next=prior[i][k]
 if(readingOrder)return '这是教材中的前一节，按阅读顺序回看。'
 return lessonAt(i).why?.[k] || '先回顾「'+topicName(next)+'」：'+learnText(next)
}
function trailList(limit=trails.length){
 return trails.slice(0,limit).map((t,k)=>B('resumeTrail','<span>'+esc(t.question)+'<small>PDF '+t.page+'　·　'+esc(t.visited.map(topicName).join(' → '))+'</small></span><em>'+(t.done?'回顾':t.stack.length>1?'继续补学':'继续探索')+'</em>'+icon('right'),k,'trailRow')).join('')
}
function exploration(){
 ensurePrimerCover()
 const target=trailTarget(), i=target<0?guidePageTopic(pageNum):target
 const question=lessonAt(i).question||'从「'+topicName(i)+'」开始探索'
 const deps=prior[i].slice(0,3)
 const cases=volumes.filter(v=>v.id!==bookId && guidedBooks.has(v.id)).slice(0,3)
 const prompts=v=>v.id==='primer'?fieldNotes['数组传参'].question:fieldNotes[/微积分/.test(v.title)?'积分上限函数':/网络/.test(v.title)?'缓存与更新':'队列与等待'].question
 return '<div class="wrap discovery"><div class="bar"><h1>探索</h1><div class="buttons">'+B('notebookExample',icon('pencil')+' 整理笔记','','quietLink')+B('paths',icon('list')+' 全书路径','','quietLink')+'</div></div>'+
 '<form id="goalForm">'+icon('search')+'<input id="goal" autocomplete="off" maxlength="260" aria-label="本书学习目标" placeholder="想弄懂什么？输入本书概念或问题…"><button aria-label="查找相关知识">'+icon('arrow')+'</button></form><div id="goalHits"></div>'+
 '<div class="caseHero"><div><small>'+esc(volumes.find(v=>v.id===bookId).title)+'　 /　 PDF '+sourcePage(i)+'</small><h2>'+esc(question)+'</h2><div class="buttons">'+B('beginTrail',icon('spark')+' 开始探索',i,'launch')+B('page','阅读原文 '+icon('arrow'),sourcePage(i),'quietLink')+'</div></div>'+
 '<div class="branches"><svg viewBox="0 0 400 200" preserveAspectRatio="none" aria-hidden="true">'+deps.map((j,k)=>'<line x1="92" x2="300" y1="'+(100+(k-(deps.length-1)/2)*69)+'" y2="100"/>').join('')+'</svg>'+
 deps.map((j,k)=>'<button data-a="previewStep" data-id="'+i+'-'+k+'" style="top:'+(50+(k-(deps.length-1)/2)*34.5)+'%"><b></b>'+esc(topicName(j))+'</button>').join('')+
 '<button class="destination" data-a="topic" data-id="'+i+'"><b></b>'+esc(topicName(i))+'</button></div></div>'+
 (trails.length?'<section class="trailSection"><div class="bar"><h2>我的探索</h2>'+B('trailMap','我的地图 '+icon('arrow'),'','quietLink')+'</div>'+trailList()+'</section>':'')+
 (cases.length?'<section class="trailSection"><h2>换一本书探索</h2><div class="caseList">'+cases.map(v=>B('caseBook',jacket(v.id)+'<span><small>'+esc(v.title)+'</small>'+esc(prompts(v))+'</span>',v.id,'caseBook')).join('')+'</div></section>':'')+'</div>'
}
function bindGoal(){
 const form=$('#goalForm')
 if(!form)return
 const input=$('#goal')
 function results(submit){
  const query=input.value.trim().toLowerCase(), out=$('#goalHits')
  if(!query){out.innerHTML='';input.focus();return}
  const ranked=topics.map((t,i)=>{
   const words=unique([t.title,...t.keywords.split(' ')]).filter(w=>w.length>=2)
   const text=(words.join(' ')+ (lessonAt(i).question||'')).toLowerCase()
   let score=text.includes(query)?50:0
   for(const word of words)if(query.includes(word.toLowerCase()))score+=word.length*2
   for(let k=1;k<query.length;k++)if(text.includes(query.slice(k-1,k+1)))score++
   return {i,score}
  }).filter(x=>x.score).sort((a,b)=>b.score-a.score).slice(0,5)
  out.innerHTML=ranked.map(({i})=>row('goalMatch',topicName(i),i,'PDF '+sourcePage(i))).join('')||
   '<p>没有找到明确匹配。换个关键词，或从当前阅读页开始。</p>'+row('goalMatch',topicName(guidePageTopic(pageNum)),guidePageTopic(pageNum),'当前页')
  if(submit)out.querySelector('button')?.focus()
 }
 form.onsubmit=e=>{e.preventDefault();results(true)}
 input.oninput=()=>results(false)
}
function checkpoint(i,again){
 const note=lessonAt(i), q=again?note.retry:note.test
 if(q)return q
 // A recall check for other books, based on actual summaries, never invented facts.
 const text=learnText(i)
 if(!topics[i].summary||topics.length<3)return null
 const others=topics.map((_,n)=>n).filter(n=>n!==i && topics[n].summary)
 if(others.length<2)return null
 const correct=(i+(again?1:0))%3
 const choices=[others[0],others.at(-1)]
 choices.splice(correct,0,i)
 return again?['哪句话描述了「'+topicName(i)+'」？',...choices.map(n=>learnText(n)),correct,0]:
  ['根据这段解释选出概念：'+text,...choices.map(topicName),correct,0]
}
let activeTrail, pendingStep
const currentStep=()=>activeTrail.stack.at(-1)
const trailOnPage=page=>activeTrail&&!activeTrail.done&&currentStep().page===page?activeTrail.id:undefined
const studyLesson=s=>lessonAt(s.i).focus?.[s.focus]
const studyQuiz=s=>s.cloud?.quiz||(s.retry?studyLesson(s)?.retry:studyLesson(s)?.test)||checkpoint(s.i,s.retry)
const studyHint=s=>s.cloud?.explanation||studyLesson(s)?.hint||learnText(s.i)
function detourTarget(s,j){
 const focus=s.dialog?.gap===j?s.dialog.route:undefined
 const detail=lessonAt(j).focus?.[focus]
 return {title:detail?.title||topicName(j),page:detail?.page||sourcePage(j),focus:detail?focus:undefined}
}
function revealHint(s){
 if(!s.reveal)captureMaterial(activeTrail,s,'hint',s.cloud?'AI 讲解':'学习提示',studyHint(s))
 s.reveal=true
}
function recordStep(step,status){
 activeTrail.events.push({i:step.i,status,at:Date.now()})
 saveTrails()
}
function startTrail(i,question='',origin=sourcePage(i),ratio=0){
 const step={i,page:origin,ratio}
 activeTrail={id:trailId(),materials:[],question:question||lessonAt(i).question||'怎样理解「'+topicName(i)+'」？',page:origin,
  visited:[i],stack:[step],events:[],done:false}
 trails.unshift(activeTrail)
 captureMaterial(activeTrail,step,'question','最初的问题',activeTrail.question)
 recordStep(step,'已接触')
 openStep()
}
function openStep(){
 const step=currentStep()
 closeSide()
 if(screen!=='reader')screen='reader'
 focusId=step.i
 pageNum=state.page=step.page
 state.ratio=scrollYratio=step.ratio||0
 state.started=true
 save()
 render()
 guide()
}
function guide(){
 const t=activeTrail, s=currentStep(),i=s.i
 if(s.dialog&&!s.dialog.closed&&!t.done)return diagnosticPanel(s,s.dialog)
 const parent=t.stack.at(-2)
 const quiz=studyQuiz(s)
 const label=readingOrder?'回看上文':'回溯前置知识'
 const next=parent?'返回「'+topicName(parent.i)+'」':'回到最初的问题'
 const heading=t.stack.map((v,k)=>B('ancestor',esc(topicName(v.i)),k,'crumb')).join(icon('right'))
 const selected=s.answer!==undefined
 const correct=selected&&quiz&&s.answer===quiz[4]
 const suggested=correct?undefined:s.dialog?.result?s.dialog.gap??undefined:s.cloud?.gap ?? (selected&&!correct?prior[i][quiz[5]]:undefined)
 const why=k=>s.dialog?.gap===prior[i][k]?s.dialog.reason:s.cloud?.gap===prior[i][k]?s.cloud.reason:reasonFor(i,k)
 const deps=prior[i].map((j,k)=>{
  const target=detourTarget(s,j)
  return B('detour','<span><strong>'+esc(target.title)+'</strong><small>'+esc(why(k))+'</small></span><em>p. '+target.page+'</em>',j,'detour'+(suggested===j?' suggested':''))
 }).join('')
 const bridge=s.focus==='attainment'&&studyLesson(s)?.page===225&&!s.retry&&prior[i].find(j=>topicName(j)==='介值与零点')
 const test=quiz?'<section class="quiz"><h3>'+(s.retry?'换个问题验证':'试着判断')+'</h3><p>'+renderRich(quiz[0])+'</p>'+
  quiz.slice(1,4).map((v,k)=>'<button data-a="answerStep" data-id="'+k+'" '+(selected?'disabled':'')+' class="'+(selected&&k===quiz[4]?'rightAnswer':s.answer===k?'wrongAnswer':'')+'"><em>'+String.fromCharCode(65+k)+'</em><span>'+renderRich(v)+'</span></button>').join('')+'</section>':''
 const explanation=studyHint(s)
 const ragBlock=typeof rag!=='undefined'&&s.cloud?.ragPassages?.length?rag.citationPills((s.cloud.citations||[]).map(p=>({page:p,snippet:s.cloud.ragPassages.find(x=>x.page===p)?.snippet||'',verified:true})),s.cloud.ragPassages,'返回探索'):''
 const done=t.done?'<div class="result"><small>本次探索结束 · '+t.visited.length+' 个主题</small><p>'+renderRich(explanation)+'</p>'+ragBlock+B('composeTrail','整理这次学习',t.id,'launch')+B('trailMap','查看我的地图 '+icon('arrow'),'','quietLink')+B('explore','回到探索')+'</div>':''
 const main=selected?'<div class="result"><strong>'+(correct?'回答正确':'这里值得再看一下')+'</strong><p>'+renderRich(explanation)+'</p>'+ragBlock+
  (correct?B('finishStep',parent?esc(next):'完成本次探索','','launch'):
  (suggested!==undefined?B('detour','先补「'+esc(detourTarget(s,suggested).title)+'」',suggested,'launch'):'')+B('repeatStep','再试一次'))+'</div>':''
 showSide('guide','学习导航','<div class="mentor"><div class="crumbs">'+heading+'</div>'+
  '<small>'+esc(s.cloud?'华为云 MaaS · AI 引导':'教材引导')+'　/　'+B('stepPage','PDF '+s.page,'','stepPage')+'</small>'+
  '<h2>'+esc(parent?studyLesson(s)?.title||topicName(i):t.question)+'</h2>'+
  (parent&&!studyLesson(s)?'<p>'+esc(parent.cloud?.gap===i?parent.cloud.reason:reasonFor(parent.i,prior[parent.i].indexOf(i)))+'</p>':'')+
  (s.dialog?.result?evidenceView(s.dialog):'')+
  (!parent&&t.diagnoses?.length?'<details class="basis"><summary>补学中的诊断记录</summary>'+t.diagnoses.map(r=>'<p>'+esc(topicName(r.i))+' · '+esc(r.dialog.result)+'</p>'+evidenceView(r.dialog)).join('')+'</details>':'')+
  (done||((!quiz||s.reveal||parent&&!selected?'<p>'+renderRich(explanation)+'</p>'+ragBlock:'')+
  (bridge&&!selected?B('detour','回看介值定理 · PDF '+sourcePage(bridge),bridge,'launch'):'')+
  (!correct?B('diagnose',icon('spark')+' 帮我找出卡在哪一步','','aiGuide'):'')+
  (pendingStep===s?'<p role="status">正在分析所选问题…</p>':!s.cloud?B('cloudGuide',auth?'AI 出一道新题':'连接 AI','','quietLink'):'')+
  (s.notice?'<small role="status">'+esc(s.notice)+'</small>':'')+
  test+main+(!selected&&quiz&&!s.reveal&&!parent?B('exposeHint','先看讲解','','quietLink'):'')+
  (!quiz?B('selfRead',parent?esc(next):'已阅读，结束探索','','launch'):'')+
  (deps?'<h3>'+label+'</h3>'+deps:'')+
  (parent?B('upStep',icon('back')+' 返回上一步','','quietLink'):'')+
  B('trailExplain','围绕这一步提问 '+icon('arrow'),'','quietLink')+
  B('composeTrail','整理这次学习',t.id,'quietLink')))+
  '</div>')
}
function backTo(k){
 const from=currentStep()
 for(const child of activeTrail.stack.slice(k+1)){
  if(child.dialog?.result)(activeTrail.diagnoses??=[]).push({i:child.i,dialog:child.dialog})
 }
 activeTrail.stack.length=k+1
 const s=currentStep()
 if(from!==s)captureMaterial(activeTrail,s,'source','返回「'+topicName(s.i)+'」','从 PDF 第 '+from.page+' 页回到第 '+s.page+' 页，重新检验这一步。')
 s.retry=true;delete s.answer;delete s.cloud;delete s.notice;s.reveal=false
 saveTrails();openStep()
}
async function cloudGuide(){
 if(!auth){settings();return}
 const t=activeTrail,s=currentStep(),i=s.i
 if(pendingStep===s)return
 const answer=s.answer, retry=s.retry
 pendingStep=s;delete s.notice;guide()
 const context=j=>({index:j,title:topicName(j).slice(0,100),summary:learnText(j).slice(0,450)})
 try{
  let retrieved={passages:[]}
  if(typeof rag!=='undefined'){
   try{retrieved=await rag.retrieve(t.question+' '+topicName(i),{topK:3,boostPages:[s.page,...prior[i].slice(0,4).map(sourcePage)]})}catch{}
  }
  const response=await fetch(auth.base+'/qa/guide',{method:'POST',headers:{Authorization:'Bearer '+auth.token,'Content-Type':'application/json'},
   body:JSON.stringify({question:t.question.slice(0,900),target:context(i),candidates:readingOrder?[]:prior[i].slice(0,8).map(context),
    previous:s.answer===undefined?'':studyQuiz(s)?.[s.answer+1]?.slice(0,300)||'',
    passages:retrieved.passages.map(p=>({page:p.page,text:p.text.slice(0,550)}))}),signal:AbortSignal.timeout(60000)})
  if(!response.ok)throw Error()
  const result=await response.json()
  if(t!==activeTrail||s!==currentStep()||s.dialog&&!s.dialog.closed||t.done||s.answer!==answer||s.retry!==retry)return
  if(result.gap!==null&&!prior[i].includes(result.gap))throw Error()
  s.cloud={...result,ragPassages:retrieved.passages,quiz:[result.prompt,...result.choices,result.correct,prior[i].indexOf(result.gap)]}
  delete s.answer;s.reveal=false
 }catch{s.notice='AI 暂不可用，仍可通过教材引导继续。'}
 finally{
  if(pendingStep===s)pendingStep=null
  saveTrails()
  if(t===activeTrail&&s===currentStep()&&panel==='guide')guide()
 }
}
const trailActions={
 paths:()=>go('paths'),
 previewStep:id=>{const [i,k]=id.split('-').map(Number);showSide('why','为什么要学它','<h2>'+esc(topicName(prior[i][k]))+'</h2><p>'+esc(reasonFor(i,k))+'</p>'+B('beginTrail','从这里开始',prior[i][k],'primary'))},
 caseBook:id=>location.assign('?'+new URLSearchParams({book:id,open:'case'})),
 goalMatch:i=>startTrail(+i,$('#goal').value.trim()),
 beginTrail:i=>startTrail(+i),
 stuck:()=>{
  if(activeTrail&&!activeTrail.done&&currentStep().page===pageNum&&!selectedText)return guide()
  const quote=selectedText.trim().slice(0,500)
  const i=guidePageTopic(pageNum)
  selectedText='';getSelection()?.removeAllRanges()
  startTrail(i,quote?'这里为什么成立？「'+quote+'」':'',pageNum,scrollYratio)
 },
 resumeTrail:k=>{activeTrail=trails.splice(+k,1)[0];trails.unshift(activeTrail);saveTrails();openStep()},
 stepPage:openStep,cloudGuide,
 exposeHint:()=>{revealHint(currentStep());saveTrails();guide()},
 trailExplain:()=>{chat();askBox.value=activeTrail.question+'\n请结合「'+topicName(currentStep().i)+'」这一步说明。';askBox.focus()},
 answerStep:k=>{
  const s=currentStep()
  if(s.answer!==undefined)return
  const q=studyQuiz(s)
  if(!q||![0,1,2].includes(+k))return
  s.answer=+k
  const correct=s.answer===q[4],hint=s.reveal||activeTrail.stack.length>1
  const title=(s.retry?'换题验证':'作答')+' · '+(correct?'答对':'答错')+' · '+(hint?'已展示讲解':'未展开讲解')
  const response=captureMaterial(activeTrail,s,s.retry?'check':'answer',title,q[0]+'\n我选择了「'+q[s.answer+1]+'」'+(correct?'。':'，参考答案是「'+q[q[4]+1]+'」。'))
  response.attempt={prompt:q[0],reply:q[s.answer+1],correct,hintShown:hint,source:s.cloud?'ai':'book'}
  if(!hint||s.cloud&&!s.reveal)captureMaterial(activeTrail,s,'hint',s.cloud?'AI 讲解':'答后讲解',studyHint(s))
  recordStep(s,correct?'验证通过':'待补学')
  guide()
 },
 repeatStep:()=>backTo(activeTrail.stack.length-1),
 ancestor:k=>{if(+k<activeTrail.stack.length-1)backTo(+k)},
 detour:j=>{
  const prev=currentStep()
  if(!prior[prev.i].includes(+j))return
  if(pageNum===prev.page)prev.ratio=scrollYratio
  const target=detourTarget(prev,+j)
  if(target.focus)prev.focus=target.focus
  const s={i:+j,page:target.page,focus:target.focus,ratio:0}
  activeTrail.stack.push(s)
  if(!activeTrail.visited.includes(+j))activeTrail.visited.push(+j)
  captureMaterial(activeTrail,s,'source','回看「'+target.title+'」','从 PDF 第 '+prev.page+' 页跳到第 '+s.page+' 页。')
  captureMaterial(activeTrail,s,'hint','补学提示',studyHint(s))
  recordStep(s,prev.dialog?.gap===+j?'待补学':'已接触')
  openStep()
 },
 upStep:()=>backTo(activeTrail.stack.length-2),
 selfRead:()=>{recordStep(currentStep(),'已阅读');trailActions.finishStep()},
 finishStep:()=>{
  if(activeTrail.stack.length>1)return trailActions.upStep()
  activeTrail.done=true;saveTrails();guide()
 },
 trailMap:()=>{personal=true;focusId=activeTrail?.stack[0].i??trails[0]?.stack[0].i??focusId;go('map')}
}
