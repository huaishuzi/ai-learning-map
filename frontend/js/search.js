let searchId=0, indexedPages
async function ensurePages(){
 if(indexedPages)return indexedPages
 const response=await fetch(isPrimer?'primer-pages.txt':assetURL(bookId)+'pages.json')
 if(!response.ok)return null
 const pages=isPrimer?(await response.text()).split(/.*PDF [0-9]+ \/ 746.*/).slice(1):await response.json()
 if(!Array.isArray(pages)||pages.length!==pageCount||!pages.every(p=>typeof p==='string'))return null
 indexedPages=pages.map(page=>page.replace(/\s+/g,' ').trim())
 return indexedPages
}
async function searchIndex(key){
 const pages=await ensurePages()
 if(!pages)return null
 const hits=[],term=key.toLowerCase()
 pages.forEach((text,i)=>{
  const pos=text.toLowerCase().indexOf(term)
  if(pos>=0)hits.push([i+1,text.slice(Math.max(0,pos-16),pos+52)])
 })
 return hits
}
function fullSearch(term){
 showSide('full','搜索全书','<form id="fullform"><input maxlength="80" id="fulltext" placeholder="输入术语或代码" value="'+esc(term)+'"><button class="primary">搜索</button></form><p id="count"></p><div id="hits"></div>')
 $('#fulltext').focus()
 $('#fullform').onsubmit=async e=>{
  e.preventDefault()
  const key=$('#fulltext').value.trim(),id=++searchId
  if(!key)return
  const hits=$('#hits'),counter=$('#count')
  hits.innerHTML='';counter.textContent='正在检索…'
  function display(rows){
   if(id!==searchId)return
   counter.textContent='找到 '+rows.length+' 个匹配页面'
   hits.innerHTML=rows.map(([n,s])=>row('hit',s,n,'PDF '+n)).join('')
  }
  try{
   if(!document.querySelector('#file').files.length){
    const matches=await searchIndex(key)
    if(matches)return display(matches)
   }
  }catch{}
  if(!pdf)return counter.textContent='请先从书架载入原书'
  const rows=[]
  for(let n=1;n<=pdf.numPages&&id===searchId&&hits.isConnected;n++){
   const page=await pdf.getPage(n)
   const text=(await page.getTextContent()).items.map(v=>v.str).join('')
   const k=text.toLowerCase().indexOf(key.toLowerCase())
   if(k>=0)rows.push([n,text.slice(Math.max(0,k-18),k+45)])
   if(n%20===0){display(rows);counter.textContent+='　已检查 '+n+' 页'}
  }
  display(rows)
 }
 if(term)$('#fullform').requestSubmit()
}
