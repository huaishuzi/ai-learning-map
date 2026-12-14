(()=>{
 const panel=document.getElementById('startup')
 const status=document.getElementById('startupStatus')
 const pick=document.getElementById('pickBooks')
 const input=document.getElementById('packages')
 const fromServer=!!window.studioLibrary?.active
 // Only a preview that actually injected a library can answer this probe.
 if(location.hash==='#learning-map-ready'&&parent!==window){
  if(fromServer)parent.postMessage('learning-map-ready','*')
  return
 }
 function start(){
  const sources=document.getElementById('appScripts').content.querySelectorAll('script')
  function failed(){
   panel.hidden=false
   status.textContent='页面资源加载失败，请检查 frontend 文件夹是否完整，然后刷新。'
  }
  for(const source of sources){
   const script=document.createElement('script')
   script.async=false
   script.src=source.getAttribute('src')
   script.onerror=failed
   if(source===sources[sources.length-1])script.onload=()=>{
    if(!document.getElementById('surface').childElementCount)failed()
    else panel.hidden=true
   }
   document.body.append(script)
  }
 }
 if(fromServer){start();return}

 // Only check known project ports on this machine. Never forward arbitrary
 // query parameters, book contents, or credentials across origins.
 function findPreview(){
  return new Promise(resolve=>{
   if(!['localhost','127.0.0.1','[::1]'].includes(location.hostname)&&location.protocol!=='file:')return resolve(null)
   const probes=new Map()
   const timeout=setTimeout(()=>finish(null),1400)
   function finish(origin){
    clearTimeout(timeout)
    window.removeEventListener('message',receive)
    for(const frame of probes.values())frame.remove()
    resolve(origin)
   }
   function receive(event){
    if(event.data==='learning-map-ready'&&probes.get(event.origin)?.contentWindow===event.source)finish(event.origin)
   }
   window.addEventListener('message',receive)
   for(const port of [5221,5205,5215]){
    if(location.port===String(port))continue
    const origin='http://127.0.0.1:'+port
    const frame=document.createElement('iframe')
    probes.set(origin,frame)
    frame.hidden=true
    frame.referrerPolicy='no-referrer'
    frame.src=origin+'/#learning-map-ready'
    document.body.append(frame)
   }
  })
 }
 async function open(){
  panel.hidden=false
  let books
  try{books=await portableBooks.storage()}catch{books=[]}
  if(books.length){
   window.studioLibrary=portableBooks.library(books)
   start()
   return
  }
  const origin=await findPreview()
  if(origin){
   const target=new URL('/',origin)
   const query=new URLSearchParams(location.search)
   if(/^[0-9a-f]{64}$/.test(query.get('book')))target.searchParams.set('book',query.get('book'))
   if(/^[a-z]{1,16}$/.test(query.get('open')||''))target.searchParams.set('open',query.get('open'))
   location.replace(target.href)
   return
  }
  if(!window.isSecureContext||!window.indexedDB||!window.DecompressionStream){
   status.textContent='请用新版 Edge 或 Chrome 打开 frontend/index.html，或按 README 启动本地预览。'
   return
  }
  status.textContent='从项目的 exports 文件夹选择 .lmap 书包，可一次添加多本。书包保存在当前浏览器中。'
  pick.hidden=false
 }
 pick.onclick=()=>input.click()
 input.onchange=async()=>{
  if(!input.files.length)return
  panel.hidden=false
  pick.hidden=true
  try{
   const batch=[]
   for(const file of input.files){
    status.textContent='正在校验 '+file.name
    batch.push(await portableBooks.unpack(file))
   }
   const books=await portableBooks.storage(batch)
   if(window.studioLibrary){location.replace('?book='+window.studioLibrary.active.meta.id+'&open=shelf');return}
   window.studioLibrary=portableBooks.library(books)
   start()
  }catch(err){
   status.textContent=err.name==='QuotaExceededError'?'浏览器存储空间不足，请使用项目预览服务。':'无法添加书包。请选择完整的 .lmap 文件，并允许浏览器保存本地数据。'
   pick.hidden=false
   console.warn(err)
   if(window.studioLibrary){panel.hidden=true;toast(status.textContent)}
  }finally{input.value=''}
 }
 open().catch(()=>{
  panel.hidden=false
  status.textContent='当前预览限制了本地存储，请用浏览器打开 frontend/index.html，或按 README 启动本地预览。'
 })
})()
