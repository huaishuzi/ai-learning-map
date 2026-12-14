let chatStart=0,quote='',fromPage=0
const askBox=$('#question')
function chatContext(){
 $('#quote').innerHTML=quote?'<div class="bar"><small>PDF '+fromPage+'　'+esc(quote.slice(0,64))+'</small>'+I('clearQuote','close','移除引用')+'</div>':'<small>'+esc(topicName(focusId))+'　·　PDF '+pageNum+'</small>'
 $('#model').textContent=auth?'已连接 · '+auth.name:'离线示例 · 连接后端'
 $('#talk .primary').disabled=busy
}
function chat(){
 const msgs=historyList.map((r,j)=>j<chatStart?'':'<div class="user">'+esc(r.q)+'</div>'+(r.quote?'<blockquote>'+esc(r.quote.slice(0,120))+'</blockquote>':'')+'<div class="replyBody" data-reply="'+j+'">'+renderMarkdown(r.answer)+'</div>'+
 (r.summary&&typeof rag!=='undefined'?rag.citationPills(r.citations,r.ragPassages,'返回对话'):'')+
 (j===historyList.length-1&&!busy&&r.followup&&!r.dismissed?'<div class="basis"><small>想确认一下</small><p>'+renderRich(r.followup)+'</p><small>直接在下方回答，或'+B('dismissProbe','跳过追问',j,'text')+'</small></div>':'')+
 (j===historyList.length-1&&!busy?B('diagnoseChat',/不懂|不会|不明白|为什么|看不|怎么|卡住|不理解/.test(r.q)?'还卡在哪一步？一起找原因':'深入诊断',j,'aiGuide'):'')+
 (r.summary?'<div class="receipt">'+B('collectReply','收集',j,'text')+B('clipAnswer',icon('plus')+' 加入笔记',j,'text')+B('record',icon('network')+(r.removed?'整理归档':'已归档 · '+esc(r.title)),j,'text')+(topics[r.i]?B('showMap','知识地图',j,'soft')+B('refs','原书出处',j,'soft'):'')+'</div>':'')+(library[offline.followups?.[r.k]]&&j===historyList.length-1?row('ask',library[offline.followups[r.k]][2],offline.followups[r.k]):'')).join('')
 const suggest=suggestionsFor(focusId)
 showSide('chat',icon('spark')+' AI 对话',B('new',icon('plus')+' 新对话','','text')+msgs+(busy?'<p>正在整理回答…</p>':(!msgs?'<h2>想了解哪一部分？</h2><p>'+(auth?'提问会结合引用和上一轮摘要。':!library.length?'本书暂无预设问答，请连接项目后端。':'离线模式使用预设问答，可连接项目后端自由提问。')+'</p>'+suggest.map(k=>row('ask',library[k][2],k)).join(''):'')))
 chatContext()
 if(msgs)$('#content').scrollTop=$('#content').scrollHeight
 if(innerWidth>720)askBox.focus()
}
async function send(q){
 if(!q||busy)return
 const last=historyList.at(-1)
 if(auth&&!quote&&historyList.length>chatStart&&last.followup&&!last.dismissed){
  if(q.length>500){toast('诊断回复最多 500 字，可跳过追问后发送完整问题');return}
  last.dismissed=true;persist();askBox.value=''
  trailActions.diagnoseChat(historyList.length-1)
  currentStep().dialog.prompt=last.followup
  return replyToProbe(q)
 }
 const prev=historyList.slice(chatStart).findLast(r=>r.summary)
 const r={id:trailId(),trail:trailOnPage(quote?fromPage:pageNum),at:Date.now(),q,quote,page:quote?fromPage:pageNum,i:-1,answer:'',removed:true},original=focusId
 historyList.push(r);busy=true;askBox.value='';quote='';selectedText='';chat()
 try{
  const context=activeBook.meta.book+'，PDF 第 '+r.page+' 页，主题「'+topicName(original)+'」。'+(r.quote?'引用：'+r.quote.slice(0,300):'')+'\n'
  const idx=historyList.length-1
  const result=await askQuestion(q,prev,context,{onDelta:partial=>{
   r.answer=partial
   const box=document.querySelector('[data-reply="'+idx+'"]')
   if(box&&panel==='chat'){box.innerHTML=renderMarkdown(partial);$('#content').scrollTop=$('#content').scrollHeight}
  }})
  Object.assign(r,{removed:false},result)
  if(r.summary&&r.i>=0){focusId=r.i;drawGraph();toast('已归档 · '+topicName(r.i))}
 }catch(e){r.answer=e.message.includes('问答')?e.message:'服务暂不可用，请检查连接。'}
 busy=false;persist()
 if(screen==='home'||screen==='archive')render()
 if(panel==='chat')chat()
}
function record(j){
 const r=historyList[j]
 showSide('record','知识归档',B('chat',icon('left')+' 对话','','text')+'<h3>标题</h3><input id="rtitle" value="'+esc(r.title)+'"><h3>浓缩要点</h3><textarea id="summary" rows="5">'+esc(r.summary)+'</textarea><select>'+topics.map((t,i)=>'<option value="'+i+'" '+(r.i===i?'selected':'')+'>'+esc(t.title)+'</option>').join('')+'</select><div class="buttons">'+B('saveRec',r.removed?'加入地图':'保存',j,'primary')+(r.removed?'':B('remove','收回节点',j))+'</div>'+B('collectReply','收集',j,'text')+B('clipAnswer',icon('plus')+' 加入笔记',j,'text')+'<h3>原始问答</h3><b>'+esc(r.q)+'</b><p>'+esc(r.answer)+'</p>'+row('source','提问位置',r.page,'PDF '+r.page)+(r.i>=0?refRows(r.i,r):''))
}
Object.assign(act,{
 dismissProbe:j=>{historyList[j].dismissed=true;persist();chat()},
 chat,ask:k=>send(library[k][2]),askTopic:()=>{chat();askBox.value=topicName(focusId)+'：';askBox.focus()},
 explain:()=>{quote=selectedText;fromPage=pageNum;chat()},clearQuote:()=>{quote='';chatContext()},
 new:()=>{if(!busy){chatStart=historyList.length;quote='';askBox.value='';chat()}},
 showMap:j=>{personal=false;go('split');focusId=historyList[j].i;drawGraph();chatContext()},
 refs:j=>{const r=historyList[j];showSide('refs','原书出处',B('chat',icon('left')+' 回到对话','','text')+'<h2>'+esc(r.title)+'</h2><p>'+esc(r.summary)+'</p>'+row('source','提问位置',r.page,'PDF '+r.page)+refRows(r.i,r))},
 record,saveRec:j=>{const r=historyList[j],i=+$('aside select').value;if(i!==r.i){delete r.ref;delete r.k}Object.assign(r,{title:$('#rtitle').value.trim()||r.title,summary:$('#summary').value.trim()||r.summary,i,removed:false});persist();focusId=i;closeSide();render();toast('已保存')},
 remove:j=>{historyList[j].removed=true;persist();closeSide();render();toast('已收回，问答保留在档案中')},
 settings:()=>settings(),offline:()=>{saveAuthSession(null);chatStart=historyList.length;chat()}
})
$('#talk').onsubmit=e=>{e.preventDefault();send(askBox.value.trim())}
askBox.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('#talk').requestSubmit()}}
function settings(){
 showSide('settings','连接项目后端','<p>连接后，问题、引用片段、候选主题摘要、相关学习状态与本次诊断回答会经项目后端发送给华为云 MaaS，普通问答可能保存在服务器。登录凭据仅用于本次连接。个人地图仍保存在此浏览器。</p><form id="login"><label>本机端口<input type="number" id="port" min="1" max="65535" value="8000" required></label><input autocomplete="username" id="username" placeholder="用户名" required><input type="password" autocomplete="current-password" id="password" required placeholder="密码"><button class="blue">登录并选择学科</button></form><p id="response"></p>'+B('offline','使用离线示例'))
 if(window.studioLibrary?.api)$('#port').closest('label').hidden=true
 $('#login').onsubmit=async e=>{
  e.preventDefault()
  const base=window.studioLibrary?.api||'http://127.0.0.1:'+$('#port').value+'/api/v1',out=$('#response')
  out.textContent='连接中…'
  try{
   const res=await fetch(base+'/auth/login',{method:'POST',body:new URLSearchParams({username:$('#username').value,password:$('#password').value}),signal:AbortSignal.timeout(6000)})
   if(!res.ok)throw Error()
   const {access_token:token}=await res.json()
   const subjects=await (await fetch(base+'/subjects',{headers:{Authorization:'Bearer '+token}})).json()
   if(!subjects.length)throw Error()
   out.innerHTML='<select>'+subjects.map(s=>'<option value="'+s.id+'">'+esc(s.name)+'</option>').join('')+'</select><button class="blue">连接此学科</button>'
   const match=subjects.find(s=>s.name===volumes.find(v=>v.id===bookId)?.title)
   if(match)out.querySelector('select').value=match.id
   out.querySelector('button').onclick=()=>{const subject=+out.querySelector('select').value;saveAuthSession({base,token,subject,name:subjects.find(s=>s.id===subject).name,subjects});chatStart=historyList.length;if(activeTrail&&!activeTrail.done&&screen==='reader'){
    const d=currentStep().dialog
    if(d&&!d.closed&&d.local)beginDiagnosis()
    else guide()
   }else chat()}
  }catch{out.textContent='连接失败，请检查服务、学科和账号。'}
 }
}
