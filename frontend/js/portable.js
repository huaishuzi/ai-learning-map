// Static previews have no /books route. Keep the selected packages in this
// browser origin, separate from the preview server's library and study records.
window.portableBooks=(()=>{
 const limits={'manifest.json':1,'book.json':32,'pages.json':128,'cover.jpg':16,'book.pdf':1024}
 const decode=new TextDecoder('utf-8',{fatal:true})
 const invalid=()=>{throw Error('书包格式或校验值有误，请重新选择项目导出的 .lmap 文件。')}
 async function digest(blob){
  const hash=await crypto.subtle.digest('SHA-256',await blob.arrayBuffer())
  return Array.from(new Uint8Array(hash),b=>b.toString(16).padStart(2,'0')).join('')
 }
 // transfer.py writes five entries with known lengths, without data descriptors.
 async function unpack(file){
  const parts=Object.create(null)
  let offset=0
  for(let i=0;i<5;i++){
   const h=new DataView(await file.slice(offset,offset+30).arrayBuffer())
   const word=k=>h.getUint16(k,true),size=k=>h.getUint32(k,true)
   if(h.byteLength!==30||size(0)!==0x04034b50||word(6)&9)invalid()
   const method=word(8),length=size(18),plain=size(22)
   offset+=30
   const name=decode.decode(await file.slice(offset,offset+word(26)).arrayBuffer())
   offset+=word(26)+word(28)
   if(!Object.hasOwn(limits,name)||parts[name]||plain>limits[name]*1048576||offset+length>file.size)invalid()
   let blob=file.slice(offset,offset+length)
   offset+=length
   if(method===8){
    const reader=blob.stream().pipeThrough(new DecompressionStream('deflate-raw')).getReader()
    const chunks=[]
    let total=0
    for(;;){
     const {done,value}=await reader.read()
     if(done)break
     total+=value.byteLength
     if(total>plain){await reader.cancel();invalid()}
     chunks.push(value)
    }
    blob=new Blob(chunks)
   }else if(method!==0)invalid()
   if(blob.size!==plain)invalid()
   parts[name]=blob
  }
  const json=async name=>JSON.parse(await parts[name].text())
  const manifest=await json('manifest.json'),id=manifest.id
  if(manifest.format!=='learning-map/1'||!/^[a-f0-9]{64}$/.test(id)||manifest.sha256?.['book.pdf']!==id)invalid()
  for(const name of Object.keys(parts)){
   if(name!=='manifest.json'&&await digest(parts[name])!==manifest.sha256[name])invalid()
  }
  const book=await json('book.json'),pages=await json('pages.json')
  if(book.schema!==1||book.meta?.id!==id||book.meta.pdf_sha256!==id||
     typeof book.meta.book!=='string'||!book.meta.book.trim()||!Number.isInteger(book.meta.pages)||book.meta.pages<1||
     !Array.isArray(pages)||pages.length!==book.meta.pages||!pages.every(p=>typeof p==='string')||
     ![book.entries,book.areas,book.topics].every(a=>Array.isArray(a)&&a.length))invalid()
  const ids=new Set(book.topics.map(t=>t.id))
  const numbers=new Set()
  if(ids.size!==book.topics.length||book.prior?.length!==ids.size)invalid()
  for(const entry of book.entries){
   const {number,pdf_page,topic_id}=entry
   if(typeof number!=='string'||!/^[1-9]\d*(\.[1-9]\d*)*$/.test(number)||numbers.has(number)||
      !ids.has(topic_id)||!Number.isInteger(pdf_page)||pdf_page<1||pdf_page>pages.length)invalid()
   numbers.add(number)
  }
  book.topics.forEach((t,i)=>{
   if(!Array.isArray(t.refs)||!t.refs.length||!t.refs.every(n=>numbers.has(n))||
      !Array.isArray(t.also)||!t.also.every(k=>ids.has(k))||
      !Array.isArray(book.prior[i])||!book.prior[i].every(j=>Number.isInteger(j)&&j>=0&&j<i))invalid()
  })
  if(!(await parts['book.pdf'].slice(0,1024).text()).includes('%PDF-')||
     new DataView(await parts['cover.jpg'].slice(0,2).arrayBuffer()).getUint16(0)!==0xffd8)invalid()
  const typed=(name,type)=>parts[name].slice(0,parts[name].size,type)
  return {id,book,pdf:typed('book.pdf','application/pdf'),cover:typed('cover.jpg','image/jpeg'),pages:typed('pages.json','application/json')}
 }
 function storage(books){
  return new Promise((resolve,reject)=>{
   const req=indexedDB.open('learning-map.portable',1)
   req.onupgradeneeded=()=>req.result.createObjectStore('books',{keyPath:'id'})
   req.onerror=()=>reject(req.error)
   req.onsuccess=()=>{
    const db=req.result
    const tx=db.transaction('books',books?'readwrite':'readonly')
    const store=tx.objectStore('books')
    if(books)for(const book of books)store.put(book)
    const all=store.getAll()
    tx.oncomplete=()=>{db.close();resolve(all.result)}
    tx.onabort=()=>{db.close();reject(tx.error)}
   }
  })
 }
 function library(books){
  const key=new URLSearchParams(location.search).get('book')
  const active=(books.find(b=>b.id===key)||books[0]).book
  const assets={}
  for(const b of books){
   assets[b.id]={'cover.jpg':URL.createObjectURL(b.cover)}
   if(b.id===active.meta.id){
    assets[b.id]['book.pdf']=URL.createObjectURL(b.pdf)
    assets[b.id]['pages.json']=URL.createObjectURL(b.pages)
   }
  }
  return {items:books.map(b=>b.book.meta),active,assets}
 }
 return {storage,unpack,library}
})()
