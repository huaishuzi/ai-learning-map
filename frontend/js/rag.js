// Client-side physical-page BM25 RAG retriever over pages.json / primer-pages.txt.
const rag=(()=>{
 const mathSymbols=new Set(['ξ','∫','∑','∏','∞','′','∂','∇','≤','≥','≠','≈','→'])
 let indexCache=null, indexBook=''
 function tokenize(text){
  const tokens=[]
  const s=String(text||'').toLowerCase()
  const words=s.match(/[a-z0-9_]+/g)||[]
  for(const w of words)if(w.length>=2||w==='c'||w==='x'||w==='h'||w==='n'||w==='t')tokens.push(w)
  const zhRuns=s.match(/[\u4e00-\u9fff]+/g)||[]
  for(const run of zhRuns){
   if(run.length===1){tokens.push(run);continue}
   for(let i=0;i<run.length-1;i++)tokens.push(run.slice(i,i+2))
   if(run.length<=4)tokens.push(run)
  }
  for(const ch of s)if(mathSymbols.has(ch))tokens.push(ch)
  return tokens
 }
 async function buildIndex(){
  if(indexCache&&indexBook===bookId)return indexCache
  const pages=await ensurePages()
  if(!pages)return null
  const t0=performance.now()
  const docCount=pages.length, docFreq=new Map(), postings=new Map(), docLen=new Float64Array(docCount)
  // Build Graph-Augmented page anchors from book.json entries & topics (100% cross-book generic).
  const pageAnchors=Array.from({length:docCount},()=>[])
  const sortedEntries=(typeof entries!=='undefined'?entries:[]).slice().sort((a,b)=>a.pdf_page-b.pdf_page)
  const byTopicId=new Map((typeof topics!=='undefined'?topics:[]).map((t,idx)=>[t.id,{t,idx}]))
  for(let k=0;k<sortedEntries.length;k++){
   const e=sortedEntries[k], start=Math.max(1,e.pdf_page||1)
   const nextStart=sortedEntries[k+1]?.pdf_page||docCount+1
   const end=Math.min(docCount,Math.max(start,nextStart-1))
   const meta=byTopicId.get(e.topic_id)?.t
   const anchor=[e.title,meta?.title,meta?.keywords].filter(Boolean).join(' ')
   for(let p=start;p<=end;p++){
    if(p===start&&meta?.summary)pageAnchors[p-1].push(anchor+' '+meta.summary)
    else pageAnchors[p-1].push(anchor)
   }
  }
  let totalLen=0
  for(let doc=0;doc<docCount;doc++){
   const tf=new Map()
   const augmented=pages[doc]+(pageAnchors[doc].length?' '+pageAnchors[doc].join(' '):'')
   const toks=tokenize(augmented)
   docLen[doc]=toks.length
   totalLen+=toks.length
   for(const tok of toks)tf.set(tok,(tf.get(tok)||0)+1)
   for(const [tok,freq] of tf){
    docFreq.set(tok,(docFreq.get(tok)||0)+1)
    let list=postings.get(tok)
    if(!list){list=[];postings.set(tok,list)}
    list.push([doc,freq])
   }
  }
  const avgdl=totalLen/Math.max(1,docCount)
  indexBook=bookId
  indexCache={pages,docCount,docFreq,postings,docLen,avgdl,indexMs:Math.round((performance.now()-t0)*10)/10}
  return indexCache
 }
 function bestWindow(pageText,terms,maxLen=520){
  if(pageText.length<=maxLen)return pageText
  const lower=pageText.toLowerCase()
  let bestPos=0,bestHits=-1
  for(let pos=0;pos<lower.length;pos+=140){
   const slice=lower.slice(pos,pos+maxLen)
   let hits=0
   for(const t of terms)if(t.length>=2&&slice.includes(t))hits++
   if(hits>bestHits){bestHits=hits;bestPos=pos}
  }
  const start=Math.max(0,bestPos-40)
  return (start>0?'…':'')+pageText.slice(start,start+maxLen).trim()+(start+maxLen<pageText.length?'…':'')
 }
 async function retrieve(query,{topK=3,boostPages=[],minScore=0.25}={}){
  const t0=performance.now()
  const idx=await buildIndex()
  if(!idx)return {passages:[],elapsedMs:0,totalPages:0}
  const qTerms=[...new Set(tokenize(query))]
  if(!qTerms.length)return {passages:[],elapsedMs:0,totalPages:idx.docCount}
  const k1=1.5,b=0.75,scores=new Map()
  for(const term of qTerms){
   const df=idx.docFreq.get(term)
   if(!df)continue
   const idf=Math.log((idx.docCount-df+0.5)/(df+0.5)+1)
   for(const [doc,tf] of idx.postings.get(term)){
    const norm=tf*(k1+1)/(tf+k1*(1-b+b*(idx.docLen[doc]/idx.avgdl)))
    scores.set(doc,(scores.get(doc)||0)+idf*norm)
   }
  }
  const boostSet=new Set((boostPages||[]).filter(p=>Number.isInteger(p)&&p>=1&&p<=idx.docCount))
  for(const p of boostSet){
   const doc=p-1
   if(scores.has(doc))scores.set(doc,scores.get(doc)*1.25)
  }
  const ranked=[...scores.entries()]
   .filter(([,score])=>score>=minScore)
   .sort((a,b)=>b[1]-a[1])
   .slice(0,topK)
  const passages=ranked.map(([doc,score])=>{
   const page=doc+1
   const full=idx.pages[doc]
   const text=bestWindow(full,qTerms,520)
   const ti=typeof pageTopic==='function'?pageTopic(page):-1
   return {
    page,
    score:Math.round(score*100)/100,
    text,
    snippet:bestWindow(full,qTerms,130),
    topic:ti>=0?ti:null,
    topicName:ti>=0&&topics[ti]?topics[ti].title:''
   }
  })
  return {passages,elapsedMs:Math.round((performance.now()-t0)*10)/10,totalPages:idx.docCount}
 }
 function citationPills(citations,passages,originLabel='返回'){
  const list=(citations&&citations.length?citations:(passages||[]).slice(0,2).map(p=>({page:p.page,snippet:p.snippet||p.text,verified:false})))
   .filter(c=>Number.isInteger(c?.page)&&c.page>=1&&c.page<=pageCount)
  if(!list.length)return ''
  const pills=list.map(c=>'<button type="button" class="ragPill'+(c.verified?' verified':'')+'" data-a="peekPage" data-id="'+c.page+'" data-origin="'+esc(originLabel)+'">'+icon('book')+' 原书依据 · PDF '+c.page+(c.verified?' ✓':'')+'</button>').join('')
  const details=list.map(c=>'<div class="ragExcerpt"><small>PDF '+c.page+(c.verified?' · 经白名单核验':' · 本地检索')+'</small><p>'+esc((c.snippet||'').slice(0,180))+'</p></div>').join('')
  return '<div class="ragCitations"><div class="ragPills">'+pills+'</div><details class="ragBasis"><summary>查看检索原书片段（'+list.length+' 处）</summary>'+details+'</details></div>'
 }
 return {tokenize,retrieve,citationPills}
})()
