Object.assign(icons,{back:'M9 5 3 11l6 6M3 11h11q7 0 7 7v1',arrow:'M4 12h16m-6-6 6 6-6 6',split:'M3 4h18v16H3zM12 4v16',pencil:'M4 16 16 4l4 4L8 20H4zM14 6l4 4',clock:'M12 2a10 10 0 1 0 .01 0M12 6v6l4 2'})
const B=(a,t,id='',c='')=>'<button type="button" class="'+c+'" data-a="'+a+'" data-id="'+esc(id)+'">'+t+'</button>'
const I=(a,k,title,c='')=>'<button class="'+c+'" data-a="'+a+'" title="'+title+'" aria-label="'+title+'">'+icon(k)+'</button>'
const row=(a,s,id,hint='')=>B(a,'<span>'+esc(s)+'</span><small>'+esc(hint)+'</small>'+icon('right'),id,'row')
const state=Object.assign({page:isPrimer?312:1,started:false,bookmarks:[],highlights:[],memo:[]},JSON.parse(localStorageSafe('work')||'{}'))
scrollYratio=state.ratio||0
let pageNum=state.page,focusId=pageTopic(pageNum),screen='explore',panel='',timer,archiveTab='memo',nodeStack=[],gClick=0
const save=()=>localStorageSafe('work',JSON.stringify(state))
const links={explore:'探索',home:'概览',shelf:'书架',map:'地图',practice:'练习',archive:'笔记'}
// v0.2 分段控件滑块：和顶部导航同一套视觉，位置由实际按钮量出来
const segKey=s=>s.closest('#graph')?'g':s.closest('.workbar')?'w':'t'
function syncSegs(from={}){
 for(const seg of document.querySelectorAll('.switch,.tabs')){
  const on=seg.querySelector('.on')
  if(!on){delete seg.dataset.thumb;continue}
  const box=(s,w,t,h)=>{seg.style.setProperty('--start',s+'px');seg.style.setProperty('--width',w+'px');seg.style.setProperty('--top',t+'px');seg.style.setProperty('--height',h+'px');seg.style.setProperty('--visible','1')}
  const to=[on.offsetLeft,on.offsetWidth,on.offsetTop,on.offsetHeight]
  if(seg.dataset.thumb)box(...to)
  else{
   const prev=from[segKey(seg)]||{x:to[0],w:to[1],t:to[2],h:to[3]}
   seg.dataset.thumb='init';box(prev.x,prev.w,prev.t,prev.h)
   requestAnimationFrame(()=>{box(...to);seg.dataset.thumb='on'})
  }
 }
}
function toast(s){$('#toast').hidden=false;$('#toast').textContent=s;clearTimeout(timer);timer=setTimeout(()=>$('#toast').hidden=true,2400)}
function jacket(id=bookId){
 const title=volumes.find(v=>v.id===id).title
 const src=id==='primer'?cover:assetURL(id)+'cover.jpg'
 return '<div class="cover"><img alt="'+esc(title)+'" '+(id==='primer'?'data-primer ':'')+(src?'src="'+src+'"':'')+'></div>'
}
function sectionHead(title,right=''){return '<div class="bar"><h2>'+title+'</h2>'+right+'</div>'}
function home(){
 const i=pageTopic(pageNum),chapter=chapterAt(pageNum),entry=entryAt(pageNum)
 const suggestions=isPrimer?unique([sampleFor(i)??6,8,11,6]).slice(0,3):[]
 return '<div class="wrap"><div class="bar intro"><h1>概览</h1>'+B('paths',icon('list')+' 全书路径','','white')+'</div>'+
 '<article class="hero">'+jacket()+'<div class="heroCopy"><div class="eyebrow">'+(state.started?'继续阅读':'推荐阅读')+'　 /　'+(isPrimer?'C 语言程序设计':esc(activeBook.meta.author))+'</div><h2>'+(isPrimer?'C Primer Plus':esc(activeBook.meta.book))+'</h2><p>'+esc(chapter?locationName():'封面与前言')+'</p><small>'+(entry&&chapter?'§ '+entry.number+'　'+esc(entry.title)+'　·　':'')+'PDF '+pageNum+' / '+pageCount+'</small><div class="buttons">'+B('reader',icon('book')+(state.started?'继续阅读':'打开阅读器'),'','primary')+B('split',icon('split')+' 分屏学习','','white')+'</div></div></article>'+
 (trails.length?'<section class="trailSection"><h2>上次探索</h2>'+trailList(1)+'</section>':'')+
 '<div class="dashboard"><section class="card">'+sectionHead('知识脉络',B('map','展开地图 '+icon('arrow'),'','text'))+'<small>'+esc(topicName(i))+(readingOrder?' 的阅读顺序':' 的前置与后续知识')+'</small>'+mini(i)+'</section>'+
 '<div class="dashCol">'+(typeof mastery!=='undefined'?mastery.homeCard():'')+
 '<section class="card questions">'+sectionHead('AI 学习助手',icon('spark'))+'<small>围绕当前章节提问</small><div>'+suggestions.map(k=>row('ask',library[k][2],k)).join('')+'</div>'+B('chat','<span>向 AI 提问…</span>'+icon('up'),'','fake')+'</section></div></div>'+
 (historyList.some(r=>r.summary)?'<section class="recent">'+sectionHead('最近归档')+archiveRows(3)+'</section>':'')+'</div>'
}
function chapterRows(){return chapters.map(c=>row('page',c.number+'　'+c.title,c.pdf_page,'PDF '+c.pdf_page)).join('')}
function paths(){
 return '<div class="wrap path">'+sectionHead('学习路径',B('map',icon('network')+' 知识地图','','white'))+'<p>'+(isPrimer?'计算机科学　/　C 语言程序设计':esc(activeBook.meta.book))+'　·　按主题探索，也可以直接进入教材。</p>'+areas.map((a,k)=>{
 const items=topics.flatMap((t,i)=>t.area===a?[i]:[])
 return '<section class="stage"><em>0'+(k+1)+'</em><div>'+sectionHead(esc(a),B('page','进入教材 '+icon('arrow'),byNum[topics[items[0]].refs[0]].pdf_page,'text'))+'<p>'+items.filter(j=>mastered[j]).length+' / '+items.length+' 已掌握</p><div class="chips">'+items.map(j=>B('topic',(mastered[j]?'✓ ':'')+esc(topicName(j)),j,'chip')).join('')+'</div></div></section>'
 }).join('')+'</div>'
}
function archiveRows(n=Infinity){return historyList.map((r,j)=>r.summary?row('record',r.title,j,r.removed?'已收回':topicName(r.i)):'').filter(Boolean).reverse().slice(0,n).join('')}
function archive(){
 const tabs={memo:'我的笔记',inbox:'收集箱'+(collection.count()?' '+collection.count():''),trails:'探索记录',qa:'问答',highlights:'高亮',bookmarks:'书签'}
 const list=archiveTab==='inbox'?collection.html():archiveTab==='memo'?notebook.list():archiveTab==='trails'?notebook.explorations():archiveTab==='qa'?archiveRows():state[archiveTab].map((m,j)=>archiveTab==='bookmarks'?row('page',chapterAt(m)?.title||'原书',m,'PDF '+m):'<div class="nbTrail">'+row('page',m.text,m.page,'PDF '+m.page)+B('clipHighlight',icon('plus')+' 加入笔记',j,'nbQuick')+'</div>').join('')
 return '<div class="wrap"><div class="bar intro"><h1>笔记</h1><div class="buttons">'+(archiveTab==='memo'?B('note','随手记','','white'):'')+B('organize',icon('pencil')+' 整理笔记','','white')+'</div></div><div class="tabs">'+Object.entries(tabs).map(([k,v])=>B('archiveTab',v,k,archiveTab===k?'on':'')).join('')+'</div>'+(list||'<div class="empty">'+icon('book')+'<p>还没有'+tabs[archiveTab]+'，从阅读和提问开始积累。</p>'+B('reader','打开阅读器','','primary')+'</div>')+'</div>'
}
function work(){
 return '<div class="work"><div class="bar workbar">'+B('shelf',icon('left')+'<span>书架</span>','','booktitle')+'<small id="location">'+esc(locationName())+'</small><div class="switch">'+[['reader','book','阅读'],['split','split','分屏'],['map','network','地图']].map(([k,ic,l])=>B(k,icon(ic)+l,'',screen===k?'on':'')).join('')+'</div>'+'<div class="readerActions">'+(screen==='map'?'':B('stuck',icon('spark')+'<span>'+(activeTrail&&!activeTrail.done&&currentStep().page===pageNum?'继续探索':'看不懂')+'</span>','','studyHelp'))+I('note','pencil','写笔记')+I('chat','spark','AI 对话','mobileAI')+'</div>'+'</div><div class="views '+screen+'">'+(screen!=='map'?pdfView():'')+(screen!=='reader'?graphHTML():'')+'</div></div>'
}
function segOn(sel,key){
 const seg=document.querySelector(sel);if(!seg)return
 seg.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.a===key))
 syncSegs()
}
function render(){
 document.querySelectorAll('#practiceReturn,.peekBack').forEach(e=>e.remove())
 collection.stop()
 const segFrom={}
 for(const seg of document.querySelectorAll('.switch,.tabs')){const on=seg.querySelector('.on');if(on)segFrom[segKey(seg)]={x:on.offsetLeft,w:on.offsetWidth,t:on.offsetTop,h:on.offsetHeight}}
 document.title='Learning Map · '+(links[screen]||'阅读')
 document.body.dataset.screen=screen
 const navScreen=screen==='paths'?'explore':screen==='split'?'map':screen==='reader'?'shelf':screen
 $('nav').innerHTML=Object.entries(links).map(([k,v])=>B(k,v,'',navScreen===k?'active':'')).join('')+I('search','search','搜索')
 $('#tools').innerHTML=screen==='shelf'?I('view',state.list?'grid':'list',state.list?'网格视图':'列表视图')+I('options','dots','书架选项'):I('chat','spark','AI 对话')+I('options','dots','更多操作')
 dismissMenu()
 $('#float').hidden=true
 $('#surface').innerHTML=({home,shelf,paths,archive,explore:exploration,practice:practice.html}[screen]||work)()
 $('#surface').scrollTop=0
 bindPDF();bindGraph();bindGoal()
 if(screen==='practice')practice.bind()
 syncSegs(segFrom)
 if(panel==='chat')chatContext()
}
function go(s){
 if(!['reader','map','split'].includes(s)||panel!=='chat')closeSide()
 if(s==='reader'||(s==='split'&&screen!=='map'))focusId=pageTopic(pageNum)
 if(s==='reader'||s==='split'){state.started=true;rememberReading(pageNum);save()}
 if(s==='map'&&screen==='home')focusId=pageTopic(pageNum)
 screen=s;render()
}
function showSide(k,title,s){
 panel=k;$('aside').hidden=false;$('#talk').hidden=k!=='chat'
 $('#asidehead').innerHTML='<strong>'+title+'</strong>'+I('close','close','关闭侧栏')
 $('#content').innerHTML=s;$('#content').scrollTop=0
}
function closeSide(){if(panel==='full')findTerm='';panel='';$('aside').hidden=true}
function topic(i){
 nodeStack.push(focusId);focusId=i;personal=false
 if(!$('#plane'))go('map')
 drawGraph();info()
}
function refRows(i,r){
 const word=isPrimer&&(i===30||r?.k===6)?'sizeof':r?.k===8?'strlen':topics[i]?.keywords.split(' ')[0]||''
 return B('fullsearch',icon('search')+' 搜索全书原文',word,'text')+referenceList(i,r).map(n=>{
  const e=byNum[n],p=isPrimer&&n==='10.4'&&(!r||r.k===6)?312:e.pdf_page
  return row('source','§ '+n+'　'+e.title,p,'PDF '+p)
 }).join('')
}
function info(){
 const i=focusId,k=library.findIndex(l=>l[0]===i)
 const list=ids=>ids.map(j=>row('jump',topicName(j),j,'第 '+topics[j].chapter+' 章')).join('')
 showSide('info','知识详情',(nodeStack.length?B('backNode',icon('left')+' 上一个知识点','','text'):'')+'<h2>'+esc(topicName(i))+'</h2><p>'+esc(k>=0?library[k][3]:topics[i].summary||topics[i].keywords)+'</p><div class="buttons">'+B('beginTrail','开始探索',i,'primary')+B('askTopic','提问')+B('master',mastered[i]?'✓ 已掌握':'标记掌握','','white')+'</div>'+(typeof mastery!=='undefined'?mastery.topicCard(i):'')+practice.forTopic(i)+notebook.related(i)+'<h3>'+beforeLabel+'</h3>'+(prior[i].map((j,k)=>B('jump','<span><strong>'+esc(topicName(j))+'</strong><small>'+esc(reasonFor(i,k))+'</small></span>'+icon('right'),j,'detour')).join('')||'<small>可以从这里开始</small>')+'<h3>'+afterLabel+'</h3>'+(list(after(i))||'<small>本分支已到末端</small>')+'<h3>原书参考</h3>'+refRows(i)+'<h3>相关问答</h3>'+historyList.map((r,j)=>recordTopics(r).includes(i)&&r.summary?row('record',r.title,j):'').join(''))
}
function toc(){showSide('toc','教材目录',chapters.map(c=>'<details '+(chapterAt(pageNum)===c?'open':'')+'><summary>'+c.number+'　'+esc(c.title)+'</summary>'+row('page','章首',c.pdf_page,'PDF '+c.pdf_page)+entries.filter(e=>e.number.startsWith(c.number+'.')).map(e=>row('page',e.number+' '+e.title,e.pdf_page,'PDF '+e.pdf_page)).join('')+'</details>').join(''));$('#content details[open]')?.scrollIntoView({block:'start'})}
function editMemo(j){
 const m=state.memo[j]||{text:selectedText,page:pageNum}
 showSide('note','阅读笔记',B('page','原书 · PDF '+m.page,m.page,'text')+(j==null?B('organize','整理笔记','','text'):B('clipMemo','加入笔记',j,'text'))+'<textarea id="memo" rows="12" placeholder="记录你的理解…">'+esc(m.text)+'</textarea>'+B('saveMemo','保存笔记',j??'','primary'))
 $('#memo').focus()
}
function search(){
 const q=$('#q').value.trim().toLowerCase(),test=s=>s.toLowerCase().includes(q)
 $('#results').innerHTML=topics.map((t,i)=>test(t.title+t.keywords)?row('topic',t.title,i,'知识点'):'').join('')+entries.filter(e=>test(e.number+' '+e.title)).map(e=>row('page',e.number+' '+e.title,e.pdf_page,'PDF '+e.pdf_page)).join('')+notebook.search(test)+state.memo.map((m,j)=>test(m.text)?row('memo',m.text,j,'笔记'):'').join('')+historyList.map((r,j)=>r.summary&&test(r.q+r.summary)?row('record',r.title,j,'问答'):'').join('')||'<p>暂无匹配结果</p>'
}
const act={
 ...Object.fromEntries([...Object.keys(links),'reader','split','explore'].map(s=>[s,()=>go(s)])),
 wake:()=>$('#reader')?.classList.remove('quiet'),close:closeSide,toc,fullsearch:term=>fullSearch(term||''),hit:n=>{findTerm=$('#fulltext').value.trim();movePage(+n);if(innerWidth<=760)closeSide()},esc:()=>$('dialog').close(),file:()=>$('#file').click(),
 page:n=>{closeSide();movePage(+n)},source:n=>{if(panel!=='chat')closeSide();movePage(+n)},
 peekPage:n=>{const prevScreen=screen,prevPanel=panel,prevScroll=$('#surface').scrollTop;peekPage(+n,'返回',()=>{screen=prevScreen;render();$('#surface').scrollTop=prevScroll;if(prevPanel==='chat')chat();else if(prevPanel==='guide')guide();else if(prevPanel==='info')info()})},
 return:restorePage,next:()=>pageTurn(1),prev:()=>pageTurn(-1),mark:toggleMark,browse:()=>setBrowse(!browse),
 larger:()=>{bookScale=Math.min(2,bookScale+.15);zoomPDF()},smaller:()=>{bookScale=Math.max(.6,bookScale-.15);zoomPDF()},
 node:i=>{
  clearTimeout(gClick)
  const run=()=>{
   if(+i!==focusId){nodeStack.push(focusId);focusId=+i;drawGraph()}
   if(panel==='info'||(!panel&&practice.issues().includes(+i)))info()
  }
  if(panel==='info')run();else gClick=setTimeout(run,260)
 },
 jump:i=>{nodeStack.push(focusId);focusId=+i;drawGraph();info()},
 topic:i=>topic(+i),info,
 backNode:()=>{focusId=nodeStack.pop();drawGraph();info()},
 local:()=>{personal=false;drawGraph();segOn('#graph .switch','local')},personal:()=>{personal=true;drawGraph();segOn('#graph .switch','personal')},
 in:()=>graphZoom(1.2),out:()=>graphZoom(.83),fit:()=>drawGraph(),
 master:()=>{mastered[focusId]=!mastered[focusId];persist();drawGraph();info()},
 archiveTab:id=>{archiveTab=id;render()},note:()=>editMemo(),memo:j=>editMemo(+j),
 saveMemo:j=>{const text=$('#memo').value.trim();if(!text)return; if(j==='')state.memo.unshift({id:trailId(),trail:trailOnPage(pageNum),text,page:pageNum,at:Date.now()});else state.memo[j].text=text;save();closeSide();selectedText='';if(screen==='archive')render();toast('笔记已保存')},
 highlight:()=>{state.highlights.unshift({id:trailId(),trail:trailOnPage(pageNum),at:Date.now(),text:selectedText,page:pageNum,ids:selectionIds});save();selectedText='';paintPDF();toast('高亮已收入学习档案')},
 findmap:()=>{const i=suggestTopic(selectedText);personal=false;go('split');focusId=i<0?pageTopic(pageNum):i;drawGraph();info()},
 search:()=>{$('#q').value='';search();$('dialog').showModal();$('#q').focus()}
}
$('#q').oninput=search
document.onclick=e=>{
 if(!e.target.closest('#pop, [data-a=options], [data-a=more]'))dismissMenu()
 const b=e.target.closest('[data-a]')
 if(e.target.closest('#notebook'))return
 if(!b){if(e.target===$('dialog'))$('dialog').close();return}
 if(b.closest('dialog')===$('dialog'))$('dialog').close()
 $('#float').hidden=true;act[b.dataset.a]?.(b.dataset.id)
}
document.ondblclick=e=>{
 const b=e.target.closest('[data-a=node]')
 if(!b)return
 clearTimeout(gClick)
 const id=+b.dataset.id
 if(id!==focusId){nodeStack.push(focusId);focusId=id;drawGraph()}
 info()
}
document.onkeydown=e=>{
 if($('#refiner').open||$('#notebook').open||$('dialog').open||e.target.matches('textarea,input,select'))return
 if(e.key==='Escape'&&collection.active()){collection.stop();return}
 if(e.key.toLowerCase()==='s'&&!e.ctrlKey&&!e.altKey&&!e.metaKey&&$('#reader')){e.preventDefault();if(!e.repeat)collection.actions.crop();return}
 if(e.key==='Escape'){$('#pop').hidden?closeSide():dismissMenu()}
 if(e.key==='/'){e.preventDefault();act.search()}
 if($('#reader')&&e.key==='ArrowRight')act.next()
 if($('#reader')&&e.key==='ArrowLeft')act.prev()
}
window.addEventListener('pagehide',save)
Object.assign(act,shelfActions,trailActions,notebook.actions,collection.actions,practice.actions)
notebook.init()
pdfReady=openPDF().catch(()=>toast('可从书架选择本机 PDF'))
const request=new URLSearchParams(location.search)
const openMode=request.get('open')
if(openMode)history.replaceState(null,'','?book='+bookId)
if(openMode==='practice'){screen='practice';render()}
else if(openMode==='inbox'){archiveTab='inbox';screen='archive';render()}
else if(openMode==='case'&&request.get('book')===bookId&&trailTarget()>=0)startTrail(trailTarget())
else if(request.get('book')===bookId&&['read','start','map','toc'].includes(openMode)){
 if(openMode==='toc'){screen='shelf';render()}
 openVolume(volumes.findIndex(v=>v.id===bookId),openMode)
}else render()
if(openMode==='notes')notebook.actions.notebookExample()
if(openMode==='crop')collection.startWhenReady()
collection.init()
