// Short diagnostic conversations are stored with their trail, independent of quiz scores.
const probes={
 '积分上限函数':[
  ['不明白 ξ 从哪里来',0,'连续函数在 [0,4] 上的积分是 12。它的平均高度是多少？',
   ['3','12','48','不知道怎么算'],0,'3','平均高度等于积分除以区间长度，12 ÷ 4 = 3。'],
  ['为什么先写差商？',1,'从 x 到 x+h 的函数增量，需要除以什么才是平均变化率？',
   ['x','h','函数值'],1,'h','差商的分母是自变量的增量 h。'],
  ['为什么 f(ξ) 能趋近 f(x)？',2,'只知道 ξ 趋近 x，还需要 f 在 x 处满足哪个条件，才能直接把极限带入？',
   ['有界','连续','单调'],1,'连续','连续性把自变量的趋近传递给函数值。']
 ],
 '数组传参':[
  ['int a[] 到底是什么类型？',1,'把 void f(int a[]) 改成等价声明。void f(____ a) 的空里填什么？',
   ['int','int *','int **'],1,'int*','函数形参中的 int a[] 会调整为 int *a。'],
  ['为什么没有带上长度？',0,'void f(int *p) 只接收一个参数。调用 f(x) 时传入了什么？',
   ['整个数组的副本','首元素地址的副本','元素数量'],1,null,'调用只传入地址值，长度要另外提供。'],
  ['sizeof 量的是什么？',2,'指针占 8 字节。int *p 指向一个有 20 个元素的数组的首元素，sizeof p 是多少？',
   ['20','80','8'],2,'8','sizeof p 量的是指针本身。']
 ]
}
const secondProbe=['能算平均高度，但不确定能否取到',0,'连续函数的平均高度在最小值和最大值之间。为什么一定能取到？',
 ['因为区间长度是正数','因为介值定理','只要可积就可以'],1,'介值定理','连续函数能取到最小值与最大值之间的每个值。']
const possible=i=>readingOrder?[]:prior[i].slice(0,8)
const diagOptions=i=>lessonAt(i).question&&probes[topicName(i)]||possible(i).map((j,k)=>[topicName(j),k])
let analyzing
function beginDiagnosis(){
 const s=currentStep()
 if(s.dialog?.result)(activeTrail.diagnoses??=[]).push({i:s.i,dialog:s.dialog})
 s.dialog={turns:[],prompt:'你在哪一步开始跟不上？'}
 saveTrails()
 guide()
}
function evidenceView(d){
 return '<details class="basis"><summary>查看判断依据 · '+d.turns.length+' 轮</summary>'+
 d.turns.map(t=>'<small>'+esc(t.prompt)+'</small><p>'+esc(t.reply)+'</p>'+(t.why?'<small>'+esc(t.why)+'</small>':'')).join('')+
 (d.override?'<p>你已更正为「'+esc(d.override)+'」</p>':'')+'</details>'
}
function diagnosticPanel(s,d){
 const i=s.i, options=diagOptions(i)
 const buttons=(a,items)=>'<div class="quiz">'+items.map((v,k)=>B(a,esc(v),k)).join('')+'</div>'
 const heading='<small>'+(d.cloud?'华为云 MaaS':auth&&!d.local?'联网诊断':'教材自查')+'　·　'+esc(topicName(i))+'</small>'
 let body=''
 if(d.cloud&&!auth&&!d.result)body='<p>请重新连接 AI，或跳过追问回到教材。</p>'+B('cloudGuide','重新连接','','launch')
 else if(analyzing===d)body='<p role="status">正在核对这一步的回答…</p>'
 else if(d.editing){
  body='<h2>你想改为哪一步？</h2>'+buttons('correctGap',[...possible(i).map(topicName),'只看当前推导'])+B('cancelGap','取消','','quietLink')
 }else if(d.result){
  const j=d.gap
  const target=j==null?null:detourTarget(s,j)
  const diagRag=typeof rag!=='undefined'&&d.ragPassages?.length?rag.citationPills((d.citations||[]).map(p=>({page:p,snippet:d.ragPassages.find(x=>x.page===p)?.snippet||'',verified:true})),d.ragPassages,'返回诊断'):''
  body=(d.notice?'<small>'+esc(d.notice)+'</small>':'')+'<h2>'+esc(d.result)+'</h2><p>'+renderRich(d.reason)+'</p>'+diagRag+evidenceView(d)+
   (target?B('acceptGap','回到「'+esc(target.title)+'」 · PDF '+target.page,j,'launch'):B('leaveDiagnosis',d.check?'换题验证':'看这一步的讲解',d.check?'verify':'hint','launch'))+
   B('editGap','判断不准，手动更正','','quietLink')+B('diagnose','重新判断','','quietLink')
 }else{
  const choices=d.probe?.[3]||(!d.turns.length?options.map(a=>a[0]):[])
  body=(d.turns.length?'<div class="lastReply">'+esc(d.turns.at(-1).reply)+'</div>':'')+
   (d.notice?'<p role="status">'+esc(d.notice)+'</p>':'')+
   '<h2>'+esc(d.prompt)+'</h2>'+buttons('chooseReply',choices)+
   (auth&&!d.local||d.probe?.[5]?'<form id="diagForm"><textarea maxlength="500" aria-label="你的回答" placeholder="'+(auth&&!d.local?'用自己的话回答…':'也可直接填写答案…')+'"></textarea><button class="launch">提交回答</button></form>':'')+
   (!choices.length&&(!auth||d.local)&&!d.probe?.[5]?B('leaveDiagnosis','从教材开始','','launch'):'')+
   (!auth?B('cloudGuide','连接 AI，用自己的话回答','','quietLink'):'')
 }
 showSide('guide','知识断点诊断','<section class="mentor diagnostic">'+heading+body+
  '<div>'+B('leaveDiagnosis','跳过，回到学习导航','','quietLink')+'</div></section>')
 const form=$('#diagForm')
 if(form)form.onsubmit=e=>{e.preventDefault();const value=form.querySelector('textarea').value.trim();if(value)replyToProbe(value)}
}
function verdict(d,result,reason,gap=null,check=false){
 Object.assign(d,{result,reason,gap,check})
}
function offlineReply(d,i,k,text){
 const opts=diagOptions(i)
 if(!d.probe){
  const option=d.turns.length===1?opts[k]:null
  if(option?.[2]){
   d.probe=option;d.prompt=option[2]
  }else if(option){
   verdict(d,'先回看你选的概念',reasonFor(i,option[1]),possible(i)[option[1]])
  }else verdict(d,'暂时无法定位','教材自查无法判断这段自由回答。可以查看讲解或手动选择前置知识。')
  return
 }
 const p=d.probe
 const correct=k===undefined?text.replace(/\s/g,'')===p[5]:k===p[4]
 const mean=topicName(i)==='积分上限函数'&&p[0]===opts[0][0]
 const attainment=p[0]===secondProbe[0]
 d.turns.at(-1).status=k===undefined&&!correct?'待确认':correct?'答对':'答错'
 if(k===undefined&&!correct){
  verdict(d,'还需要确认','自由输入与参考答案没有完全匹配，暂不判断知识缺口。'+p[6])
 }else if(correct&&mean){
  d.probe=secondProbe;d.prompt=secondProbe[2]
 }else if(correct){
  verdict(d,'这一步答对了',p[6]+' 回到原题，看看能否独立应用。',null,true)
 }else{
  if(mean||attainment)d.route=mean?'mean':'attainment'
  verdict(d,attainment?'再看看平均值为什么能取到':mean?'先弄清积分与平均高度的关系':'建议回看「'+topicName(prior[i][p[1]])+'」',p[6],prior[i][p[1]])
 }
}
async function replyToProbe(reply,k){
 const t=activeTrail,s=currentStep(),d=s.dialog,i=s.i
 if(analyzing===d||d.result)return
 const turn={prompt:d.prompt,reply}
 d.turns.push(turn)
 const snapshot=captureMaterial(t,s,'answer','诊断问答 · 第 '+d.turns.length+' 轮',turn.prompt+'\n我的回答「'+reply+'」')
 snapshot.attempt={prompt:turn.prompt,reply}
 saveTrails()
 if(auth&&!d.local&&!d.probe){
  analyzing=d;guide()
  const context=j=>({index:j,title:topicName(j).slice(0,100),summary:learnText(j).slice(0,450)})
  const quiz=studyQuiz(s)
  try{
   let retrieved={passages:[]}
   if(typeof rag!=='undefined'){
    try{retrieved=await rag.retrieve(t.question+' '+reply+' '+topicName(i),{topK:3,boostPages:[s.page,...possible(i).slice(0,4).map(sourcePage)]})}catch{}
   }
   const response=await fetch(auth.base+'/qa/diagnose',{method:'POST',signal:AbortSignal.timeout(55000),
    headers:{Authorization:'Bearer '+auth.token,'Content-Type':'application/json'},
    body:JSON.stringify({question:t.question.slice(0,900),target:context(i),candidates:possible(i).map(context),
     turns:d.turns.map(({prompt,reply})=>({prompt,reply})),previous:s.answer===undefined?'':(quiz[0]+' → '+quiz[s.answer+1]).slice(0,300),
     progress:[i,...possible(i)].map(j=>topicName(j)+' '+learningStatus(j)).join('，').slice(0,400),
     passages:retrieved.passages.map(p=>({page:p.page,text:p.text.slice(0,550)}))})})
   if(!response.ok)throw Error()
   const a=await response.json()
   const norm=v=>String(v||'').toLowerCase().replace(/[\s,，。．.！？!?:：；;、（）()[\]【】「」『』"'`’‘\-—_]+/g,'')
   if(!(reply.includes(a.evidence)||norm(reply).includes(norm(a.evidence)))||a.gap!=null&&!possible(i).includes(a.gap))throw Error()
   d.cloud=true;d.ragPassages=retrieved.passages;d.citations=a.citations||[];turn.why=a.reason
   if(d.turns.length<3&&(a.signal==='unclear'||d.turns.length===1&&k!==undefined)){
    d.prompt=a.followup||'能用自己的话解释这一步吗？哪一点还说不清？'
   }else if(a.signal==='gap')verdict(d,a.gap==null?'先理清当前推导':'建议回看「'+topicName(a.gap)+'」',a.reason,a.gap)
   else if(a.signal==='understood')verdict(d,'试着独立应用一次',a.reason,null,true)
   else verdict(d,'暂时没有足够依据',a.reason)
  }catch{
   d.local=true;d.cloud=false;d.notice='AI 暂不可用，已切换教材自查。'
   offlineReply(d,i,k,reply)
  }finally{if(analyzing===d)analyzing=null}
 }else{d.local=true;offlineReply(d,i,k,reply)}
 if(s.dialog!==d||d.closed)return
 if(turn.status){
  snapshot.title+=' · '+turn.status
  if(turn.status!=='待确认')snapshot.attempt.correct=turn.status==='答对'
 }
 if(d.result||turn.why)captureMaterial(t,s,'diagnosis',d.cloud?'AI 判断':'教材自查',[d.result,d.reason||turn.why].filter(Boolean).join('\n'))
 saveTrails()
 if(activeTrail===t&&currentStep()===s&&panel==='guide'&&!d.closed)guide()
}
function closeDiagnostic(mode){
 const s=currentStep(),d=s.dialog
 d.closed=true
 if(mode==='hint')revealHint(s)
 if(mode==='verify'){s.retry=true;s.reveal=false;delete s.cloud;delete s.answer}
 saveTrails();guide()
}
Object.assign(trailActions,{
 diagnose:beginDiagnosis,
 chooseReply:k=>{
  const s=currentStep(),d=s.dialog
  replyToProbe(d.probe?.[3][k]||diagOptions(s.i)[k][0],+k)
 },
 leaveDiagnosis:closeDiagnostic,
 acceptGap:j=>{const d=currentStep().dialog;if(d.gap!==+j)return;d.closed=true;trailActions.detour(j)},
 editGap:()=>{currentStep().dialog.editing=true;guide()},
 cancelGap:()=>{currentStep().dialog.editing=false;guide()},
 correctGap:k=>{
  const s=currentStep(),d=s.dialog,j=possible(s.i)[k]
  d.editing=false;d.override=j==null?'当前推导':topicName(j)
  delete d.route
  captureMaterial(activeTrail,s,'correction','手动更正','我选择'+(j==null?'留在当前推导。':'回看「'+topicName(j)+'」 · PDF '+sourcePage(j)+'。'))
  verdict(d,'已按你的判断调整',j==null?'留在原文，先看看这一步的推理。':reasonFor(s.i,+k),j)
  saveTrails();guide()
 },
 diagnoseChat:j=>{
  const r=historyList[j],i=topics[r.i]?r.i:guidePageTopic(r.page)
  startTrail(i,(r.q+(r.quote?'「'+r.quote.slice(0,400)+'」':'')).slice(0,900),r.quote||guidePageTopic(r.page)===i?r.page:sourcePage(i))
  beginDiagnosis()
 }
})
