let chatStart=0,quote='',fromPage=0
const askBox=$('#question')
function chatContext(){
 $('#quote').innerHTML=quote?'<div class="bar"><small>PDF '+fromPage+'　'+esc(quote.slice(0,64))+'</small>'+I('clearQuote','close','移除引用')+'</div>':'<small>'+esc(topicName(focusId))+'　·　PDF '+pageNum+'</small>'
 $('#model').textContent=auth?'已连接 · '+auth.name:'离线示例 · 登录'
 $('#talk .primary').disabled=busy
}
function chat(){
 const msgs=historyList.map((r,j)=>j<chatStart?'':'<div class="user">'+esc(r.q)+'</div>'+(r.quote?'<blockquote>'+esc(r.quote.slice(0,120))+'</blockquote>':'')+'<p data-reply="'+j+'">'+esc(r.answer)+'</p>'+
 (j===historyList.length-1&&!busy&&r.followup&&!r.dismissed?'<div class="basis"><small>想确认一下</small><p>'+esc(r.followup)+'</p><small>直接在下方回答，或'+B('dismissProbe','跳过追问',j,'text')+'</small></div>':'')+
 (j===historyList.length-1&&!busy?B('diagnoseChat',/不懂|不会|不明白|为什么|看不|怎么|卡住|不理解/.test(r.q)?'还卡在哪一步？一起找原因':'深入诊断',j,'aiGuide'):'')+
 (r.summary?'<div class="receipt">'+B('collectReply','收集',j,'text')+B('clipAnswer',icon('plus')+' 加入笔记',j,'text')+B('record',icon('network')+(r.removed?'整理归档':'已归档 · '+esc(r.title)),j,'text')+(topics[r.i]?B('showMap','知识地图',j,'soft')+B('refs','原书出处',j,'soft'):'')+'</div>':'')+(r.k===6&&j===historyList.length-1?row('ask',library[7][2],7):'')).join('')
 const suggest=isPrimer?unique([sampleFor(focusId)??6,8,11,6]).slice(0,3):[]
 showSide('chat',icon('spark')+' AI 对话',B('new',icon('plus')+' 新对话','','text')+msgs+(busy?'<p>正在整理回答…</p>':(!msgs||!historyList.at(-1)?.summary?'<h2>想了解哪一部分？</h2><p>'+(auth?'提问会结合引用和上一轮摘要。':!isPrimer?'本书暂无预设问答，请连接项目后端。':'离线模式使用预设问答，可连接项目后端自由提问。')+'</p>'+suggest.map(k=>row('ask',library[k][2],k)).join(''):'')))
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
  const result=await askQuestion(q,prev,context)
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
 refs:j=>{const r=historyList[j];showSide('refs','原书出处',B('chat',icon('left')+' 回到对话','','text')+'<h2 data-ref-index="'+esc(j)+'">'+esc(r.title)+'</h2><p>'+esc(r.summary)+'</p>'+row('source','提问位置',r.page,'PDF '+r.page)+refRows(r.i,r))},
 record,saveRec:j=>{const r=historyList[j],i=+$('aside select').value;if(i!==r.i){delete r.ref;delete r.k}Object.assign(r,{title:$('#rtitle').value.trim()||r.title,summary:$('#summary').value.trim()||r.summary,i,removed:false});persist();focusId=i;closeSide();render();toast('已保存')},
 remove:j=>{historyList[j].removed=true;persist();closeSide();render();toast('已收回，问答保留在档案中')},
 settings:()=>settings()
})
$('#talk').onsubmit=e=>{e.preventDefault();send(askBox.value.trim())}
askBox.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('#talk').requestSubmit()}}
