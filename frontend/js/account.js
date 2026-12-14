// Keep the login within this tab. Only a validated session can enable online tools.
function refreshAccount(){
 document.querySelectorAll('[data-a=account] .accountLabel').forEach(el=>el.textContent=auth?.username||'登录')
 if(panel==='chat')chatContext()
}
const settings=(()=>{
 const box=$('#account'),key='learning.session.v1',api=window.studioLibrary?.api
 const hosted=api&&/^\/[\w/-]+$/.test(api)&&!api.startsWith('//')?api:null
 let subjects=[],version=0
 const trusted=base=>hosted?base===hosted:/^http:\/\/127\.0\.0\.1:\d{1,5}\/api\/v1$/.test(base)
 const remember=session=>{
  try{
   if(session)sessionStorage.setItem(key,JSON.stringify(session))
   else sessionStorage.removeItem(key)
  }catch{}
 }
 const current=()=>volumes.find(v=>v.id===bookId)?.title
 function connected(session,subject){
  const choice=subjects.find(s=>s.id===subject)
  if(!choice)return false
  auth={...session,book:bookId,subject:choice.id,name:choice.name}
  remember(auth)
  refreshAccount()
  return true
 }
 async function list(session){
  const res=await fetch(session.base+'/subjects',{headers:{Authorization:'Bearer '+session.token},redirect:'error',signal:AbortSignal.timeout(6500)})
  if(!res.ok)throw Error()
  const rows=await res.json()
  if(!Array.isArray(rows)||!rows.length)throw Error()
  return rows
 }
 async function restore(){
  const id=++version
  let saved
  try{saved=JSON.parse(sessionStorage.getItem(key))}catch{}
  if(!saved||!trusted(saved.base)||!saved.token||Date.now()>=saved.until){remember(null);return}
  try{
   const rows=await list(saved)
   if(id!==version)return
   subjects=rows
   const match=saved.book!==bookId&&rows.find(s=>s.name===current())
   if(!connected(saved,match?match.id:saved.subject))remember(null)
  }catch{if(id===version)remember(null)}
 }
 function close(){
  version++
  box.close()
  box.replaceChildren()
 }
 function pick(session){
  const out=$('#response')
  $('#login').hidden=true
  $('#accountTitle').textContent=auth?'我的账户':'选择学科'
  $('#accountCopy').textContent=session.username
  out.innerHTML='<label>AI 对话使用的学科<select></select></label><button class="accountPrimary">'+(auth?'保存':'进入学习')+'</button>'
  const select=out.querySelector('select')
  for(const s of subjects)select.add(new Option(s.name,s.id))
  select.value=auth?.subject??subjects.find(s=>s.name===current())?.id??subjects[0].id
  out.querySelector('button').onclick=()=>{
   if(!connected(session,+select.value))return
   close()
   toast('已连接 · '+auth.name)
   if(panel==='guide'&&activeTrail&&!activeTrail.done){
    const d=currentStep().dialog
    if(d&&!d.closed&&d.local)beginDiagnosis()
    else guide()
   }
  }
 }
 function show(){
  if(box.open)return
  version++
  box.setAttribute('aria-labelledby','accountTitle')
  box.innerHTML='<button type="button" class="accountClose" aria-label="关闭登录">'+icon('close')+'</button>'+
   '<div class="accountLogo">'+icon('book')+'</div><h2 id="accountTitle">登录 Learning Map</h2>'+
   '<p id="accountCopy">使用项目账号开启 AI 学习助手</p>'+
   '<form id="login"><label>账号<input id="username" autocomplete="username" placeholder="用户名" required></label>'+
   '<label>密码<input type="password" id="password" autocomplete="current-password" placeholder="输入密码" required></label>'+
   (hosted?'':'<details><summary>本地服务设置</summary><label>后端端口<input type="number" id="port" min="1" max="65535" value="8000" required></label></details>')+
   '<button class="accountPrimary">登录</button></form><div id="response" role="status"></div>'+
   '<button type="button" id="offline">'+(auth?'退出登录':'继续本地学习')+'</button>'+
   '<small>笔记与学习进度保存在本机。使用 AI 时，问题与相关学习材料会发送到模型服务，问答可能保存在服务器。</small>'
  if(auth)pick(auth)
  $('.accountClose').onclick=close
  $('#offline').onclick=()=>{
   if(auth){
    remember(null);auth=null;subjects=[];chatStart=historyList.length
    refreshAccount()
    if(panel==='chat')chat()
    if(panel==='guide'&&activeTrail)guide()
    toast('已退出登录')
   }
   close()
  }
  $('#login').onsubmit=async e=>{
   e.preventDefault()
   const username=$('#username').value.trim(),out=$('#response'),btn=$('#login button')
   const base=hosted||'http://127.0.0.1:'+Number($('#port').value)+'/api/v1'
   if(!trusted(base)||!username){out.textContent='请检查账号和服务设置。';return}
   const id=++version
   btn.disabled=true;btn.textContent='正在登录…';out.textContent=''
   try{
    const res=await fetch(base+'/auth/login',{method:'POST',body:new URLSearchParams({username,password:$('#password').value}),redirect:'error',signal:AbortSignal.timeout(6500)})
    if(id!==version)return
    if(!res.ok){out.textContent=res.status===401?'用户名或密码错误，请重试。':'登录失败，请检查服务或账号状态。';return}
    const {access_token:token}=await res.json()
    if(!token||id!==version)return
    $('#password').value=''
    const session={username,base,token,until:Date.now()+3600000}
    const rows=await list(session)
    if(id!==version)return
    subjects=rows
    pick(session)
   }catch{out.textContent='无法连接服务或读取学科，请检查后端。'}
   finally{btn.disabled=false;btn.textContent='登录'}
  }
  box.showModal()
 }
 box.oncancel=e=>{e.preventDefault();close()}
 box.onclick=e=>{if(e.target===box&&!box.matches(':hover'))close()}
 act.account=show
 window.addEventListener('pageshow',e=>{if(e.persisted){auth=null;refreshAccount();restore()}})
 restore()
 return show
})()
