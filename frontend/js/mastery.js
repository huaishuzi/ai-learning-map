// Dynamic learner mastery & prerequisite risk propagation engine over local trails, practice, and DAG prior.
const mastery=(()=>{
 function readPracticeRows(){
  try{
   const raw=JSON.parse(localStorage.getItem(storagePrefix(bookId)+'practice.v1')||'{}')
   return raw?.rows||{}
  }catch{return {}}
 }
 function topicStats(i){
  if(!topics[i])return {status:'unseen',label:'未接触',score:null,evidence:0,independent:0,assisted:0,wrong:0,risk:[]}
  const rows=readPracticeRows()
  const bank=typeof getPracticeBank==='function'?getPracticeBank():[]
  let score=52,touched=false,evidence=0,independent=0,assisted=0,wrong=0,lastAt=0,gapMarked=false,latestGapScore=2
  for(const q of bank){
   const qTopics=[...new Set([...(q.topics||[]),...(q.steps||[]).map(s=>s.i)])]
   const r=rows[q.id]
   if(!r?.history?.length)continue
   for(const a of r.history){
    const hit=qTopics.includes(i)||a.gap===i
    if(!hit)continue
    touched=true;evidence++
    if(a.time>lastAt)lastAt=a.time
    if(a.gap===i){gapMarked=true;latestGapScore=a.score}
    if(a.checked===true&&!a.hint){score+=30;independent++}
    else if(a.checked===true&&a.hint){score+=15;assisted++}
    else if(a.checked===false){score-=24;wrong++}
    else if(a.score===2){score+=20;independent++}
    else if(a.score===1){score-=10;assisted++}
    else if(a.score===0){score-=22;wrong++}
    if(a.gap===i&&a.score<2)score-=12
   }
  }
  for(const t of trails||[]){
   for(const ev of t.events||[]){
    if(ev.i!==i)continue
    touched=true;evidence++
    if(ev.at>lastAt)lastAt=ev.at
    if(ev.status==='验证通过'){score+=24;assisted++}
    else if(ev.status==='待补学'){score-=16;wrong++}
    else if(ev.status==='已阅读'){score+=10}
   }
  }
  const qaCount=(historyList||[]).filter(r=>!r.removed&&(r.i===i||(typeof recordTopics==='function'&&recordTopics(r).includes(i)))).length
  if(qaCount){touched=true;evidence+=qaCount;score+=Math.min(12,qaCount*4)}
  if(typeof notebook!=='undefined'&&notebook.indices().includes(i)){touched=true;score+=6}
  if(mastered?.[i]){touched=true;score=Math.max(score,86)}
  if(!touched)return {status:'unseen',label:'未接触',score:null,evidence:0,independent:0,assisted:0,wrong:0,risk:[]}
  if(lastAt&&Date.now()-lastAt>3*86400000&&score<80)score=Math.max(40,score-6)
  score=Math.max(8,Math.min(100,Math.round(score)))
  let status='shaky',label='需巩固'
  if(score>=80||mastered?.[i]){status='mastered';label='已掌握'}
  else if(score>=65){status='solid';label='较稳固'}
  else if(score<45||(gapMarked&&latestGapScore<2)){status='weak';label='薄弱断点'}
  return {status,label,score,evidence,independent,assisted,wrong,lastAt}
 }
 function allStats(){
  const list=topics.map((_,i)=>topicStats(i))
  if(!readingOrder){
   for(let i=0;i<topics.length;i++){
    const deps=[...(prior[i]||[])]
    for(const d of prior[i]||[])for(const dd of prior[d]||[])if(!deps.includes(dd))deps.push(dd)
    list[i].risk=deps.filter(j=>list[j]&&(list[j].status==='weak'||list[j].status==='shaky'))
   }
  }
  return list
 }
 function summary(){
  const list=allStats()
  const touched=list.filter(s=>s.status!=='unseen')
  const masteredCount=list.filter(s=>s.status==='mastered').length
  const solidCount=list.filter(s=>s.status==='solid').length
  const shakyCount=list.filter(s=>s.status==='shaky').length
  const weakCount=list.filter(s=>s.status==='weak').length
  const atRiskCount=list.filter(s=>s.risk.length>0&&s.status!=='weak').length
  const avg=touched.length?Math.round(touched.reduce((a,b)=>a+b.score,0)/touched.length):0
  const ind=list.reduce((a,b)=>a+b.independent,0),ast=list.reduce((a,b)=>a+b.assisted,0),wrg=list.reduce((a,b)=>a+b.wrong,0)
  const totalCheck=ind+ast+wrg
  const rows=readPracticeRows()
  const bank=typeof getPracticeBank==='function'?getPracticeBank():[]
  let qDone=0,qInd=0,qAst=0,qWrg=0
  for(const q of bank){
   const a=rows[q.id]?.history?.at(-1)
   if(!a)continue
   qDone++
   if(a.checked===true&&!a.hint)qInd++
   else if(a.checked===true&&a.hint||a.score===1)qAst++
   else if(a.checked===false||a.score===0)qWrg++
   else if(a.score===2)qInd++
  }
  const weakTopics=list.map((s,i)=>({i,title:topicName(i),...s})).filter(s=>s.status==='weak'||s.status==='shaky').sort((a,b)=>(a.score??99)-(b.score??99))
  return {
   list,total:topics.length,touched:touched.length,mastered:masteredCount,solid:solidCount,shaky:shakyCount,weak:weakCount,
   atRisk:atRiskCount,avg,independentRate:qDone?Math.round(100*qInd/qDone):(totalCheck?Math.round(100*ind/totalCheck):0),
   independent:ind,assisted:ast,wrong:wrg,totalCheck,qDone,qInd,qAst,qWrg,weakTopics
  }
 }
 function mapBanner(){
  const s=summary(),top=s.weakTopics[0]
  return '<div class="masteryBar"><div class="masteryMetrics">'+
   '<span><b>'+s.touched+'</b>/'+s.total+' 已学</span>'+
   '<span>均分 <b>'+(s.touched?s.avg+'%':'—')+'</b></span>'+
   '<span class="mTag m-mastered">掌握 '+s.mastered+'</span>'+
   '<span class="mTag m-weak">薄弱 '+s.weak+'</span>'+
   (s.atRisk?'<span class="mTag m-risk">预警 '+s.atRisk+'</span>':'')+
   '</div>'+(top?B('topic','补「'+esc(top.title)+'」',top.i,'masteryJump'):'')+'</div>'
 }
 function homeCard(){
  const s=summary(),top=s.weakTopics.slice(0,3)
  return '<section class="card masteryCard">'+sectionHead('学情掌握度',B('trailMap','个人图谱 '+icon('arrow'),'','text'))+
   '<div class="masteryRow"><div class="masteryScore"><strong>'+(s.touched?s.avg+'%':'0%')+'</strong><small>'+s.touched+'/'+s.total+' 知识点</small></div>'+
   '<div class="masterySplit"><small>已练 '+s.qDone+' 题 · 独立对 '+s.qInd+' · 待巩固 '+s.qWrg+'</small>'+
   '<div class="masteryBarLine"><span style="width:'+(s.touched?s.avg:0)+'%"></span></div></div></div>'+
   (top.length?'<div class="masteryChips">'+top.map(t=>B('topic','<span class="mDot m-'+t.status+'"></span>'+esc(t.title)+' '+t.score+'%',t.i,'chip')).join('')+'</div>':'<small>完成探索或练习后实时追踪薄弱断点与前置风险。</small>')+'</section>'
 }
 function topicCard(i){
  const list=allStats(),s=list[i]
  if(!s)return ''
  const riskLinks=s.risk.slice(0,3).map(j=>B('jump',esc(topicName(j))+' ('+(list[j].score??0)+'%)',j,'mRiskLink')).join('')
  return '<div class="masteryDetail"><div class="bar"><span class="mTag m-'+s.status+'">'+s.label+(s.score!=null?' · '+s.score+'%':'')+'</span>'+
   '<small>独立 '+s.independent+' · 提示/补学 '+s.assisted+' · 待加强 '+s.wrong+'</small></div>'+
   (riskLinks?'<div class="mRiskBox"><small>前置概念待补学预警：</small>'+riskLinks+'</div>':'')+'</div>'
 }
 function practiceStrip(){
  const s=summary()
  if(!s.qDone)return ''
  return '<div class="masteryBar pcMastery"><div class="masteryMetrics">'+
   '<span>独立答对率 <b>'+s.independentRate+'%</b></span>'+
   '<span>已做 '+s.qDone+' 题 · 独立答对 '+s.qInd+' 题 · 提示辅助 '+s.qAst+' 题 · 待巩固 '+s.qWrg+' 题</span>'+
   (s.weakTopics[0]?'<span class="mTag m-weak">优先补学：'+esc(s.weakTopics[0].title)+'</span>':'')+
   '</div></div>'
 }
 return {topicStats,allStats,summary,mapBanner,homeCard,topicCard,practiceStrip}
})()
