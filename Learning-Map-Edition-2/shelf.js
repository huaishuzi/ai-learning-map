Object.assign(icons,{
 dots:'M5 11a1 1 0 1 0 .01 2A1 1 0 1 0 5 11M12 11a1 1 0 1 0 .01 2A1 1 0 1 0 12 11M19 11a1 1 0 1 0 .01 2A1 1 0 1 0 19 11',
 list:'M3 5h18M3 10h18M3 15h18M3 20h11',
 grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 check:'M4 12l5 5L20 6'
})
const volumes=[{title:'C Primer Plus',first:1,last:746,label:'第 6 版 · 中文版',subtitle:'Stephen Prata'}]
function rememberReading(page){state.page=page}
function bookmark(){return {page:state.started?state.page:1,progress:state.started?Math.max(1,Math.round(state.page/746*100))+'%':'新书'}}
function shelf(){
 const ids=volumes.map((_,k)=>k)
 return '<div class="library '+(state.list?'libraryList':'')+'"><h1>书架</h1><div class="volumes">'+ids.map(k=>{
 const v=volumes[k],b=bookmark(k)
 return '<article class="volume"><button class="openBook" data-a="volume" data-id="'+k+'" aria-label="阅读'+v.title+'" title="'+v.title+' · '+v.label+'">'+jacket()+'</button><div class="volumeDesc"><h2>'+v.title+'</h2><p>'+v.label+'　·　'+v.subtitle+'</p></div><div class="bookMeta"><span class="'+(state.started?'progress':'')+'" style="--read:'+b.progress+'">'+b.progress+'</span><button data-a="more" data-id="'+k+'" aria-label="'+v.title+' 选项">'+icon('dots')+'</button></div></article>'
 }).join('')+'</div><small class="total">'+volumes.length+' 本书'+'</small></div>'
}
function dismissMenu(){$('#pop').hidden=true}
function menu(anchor,html){
 const pop=$('#pop'),rect=anchor.getBoundingClientRect()
 if(!pop.hidden&&pop.anchor===anchor)return dismissMenu()
 pop.anchor=anchor;pop.innerHTML=html;pop.hidden=false
 pop.style.left=Math.max(8,Math.min(innerWidth-pop.offsetWidth-10,rect.right-pop.offsetWidth))+'px'
 const below=rect.bottom+pop.offsetHeight+10<innerHeight
 pop.style.top=(below?rect.bottom+7:Math.max(5,rect.top-pop.offsetHeight-7))+'px'
 pop.style.transformOrigin=(rect.left+rect.width/2-pop.offsetLeft)+'px '+(below?'top':'bottom')
}
window.addEventListener('resize',dismissMenu)
$('#surface').addEventListener('scroll',dismissMenu)
const shelfActions={
 view:()=>{state.list=!state.list;save();render()},

 volume:k=>{closeSide();movePage(bookmark(+k).page,false)},
 start:k=>{closeSide();movePage(volumes[k].first,false)},
 options:()=>menu($('[data-a=options]'),(screen==='shelf'?B('file',icon('plus')+'载入本书 PDF')+B('chat',icon('spark')+'AI 对话'):B('shelf',icon('book')+'返回书架'))+B('toc',icon('list')+'教材目录')+B('archive',icon('clock')+'学习档案')),
 more:k=>{
  const v=volumes[k]
  menu($('[data-a=more][data-id="'+k+'"]'),'<strong>'+v.title+'</strong><small>'+v.label+'　·　PDF '+v.first+' – '+v.last+'</small>'+B('volume',icon('book')+'打开阅读器',k)+B('start',icon('back')+'从头阅读',k)+B('volumeMap',icon('network')+'查看知识地图',k)+B('toc',icon('list')+'教材目录'))
 },
 volumeMap:k=>{focusId=pageTopic(bookmark(+k).page);personal=false;go('map')}
}
