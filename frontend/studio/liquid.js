// The map's RG channels encode the sample offset at each point on a rounded lens.
// Generate on size changes only. Text stays outside the backdrop filter.
;(()=>{
 const selectors='.readerActions,.booktitle,nav,#tools button,.switch,.zoom,.readbar,#pop,#float,dialog'
 const defs=document.createElementNS('http://www.w3.org/2000/svg','svg')
 defs.setAttribute('width','0');defs.setAttribute('height','0');defs.style.position='absolute'
 defs.setAttribute('aria-hidden','true')
 document.body.append(defs)
 const fx=new WeakMap(),reduced=matchMedia('(prefers-reduced-motion: reduce)')
 const lensSupport=/Chrome\//.test(navigator.userAgent)&&CSS.supports('backdrop-filter','url("#lens") blur(1px)')
 let next=0
 function lens(el,w,h){
  const r=Math.min(w/2,h/2,parseFloat(getComputedStyle(el).borderTopLeftRadius)||24)
  const bevel=Math.min(11,r*.48),depth=bevel*1.34
  const canvas=document.createElement('canvas')
  canvas.width=w;canvas.height=h
  const ctx=canvas.getContext('2d'),map=ctx.createImageData(w,h)
  for(let j=0;j<h;j++)for(let i=0;i<w;i++){
   const x=i+.5,y=j+.5
   const nx=x-Math.min(w-r,Math.max(r,x)),ny=y-Math.min(h-r,Math.max(r,y))
   const length=Math.hypot(nx,ny)
   const t=Math.max(0,Math.min(1,(r-length)/bevel))
   const slope=(1-t)**2*(1+2*t)
   const f=-126*slope/(length||1),k=4*(w*j+i)
   map.data[k]=128+f*nx;map.data[k+1]=128+f*ny;map.data[k+3]=255
  }
  ctx.putImageData(map,0,0)
  let filter=fx.get(el)
  if(!filter){
   filter=document.createElementNS(defs.namespaceURI,'filter')
   filter.id='lens'+(++next)
   filter.setAttribute('color-interpolation-filters','sRGB')
   for(const [k,v] of Object.entries({x:'0%',y:'0%',width:'100%',height:'100%'}))filter.setAttribute(k,v)
   defs.append(filter);fx.set(el,filter)
  }
  filter.innerHTML='<feImage href="'+canvas.toDataURL()+'" x="0" y="0" width="100%" height="100%" preserveAspectRatio="none" result="offsets"/><feDisplacementMap in="SourceGraphic" in2="offsets" scale="'+(depth*2)+'" xChannelSelector="R" yChannelSelector="G"/>'
  el.style.setProperty('--bend','url("#'+filter.id+'")')
 }
 function selectTab(){
  const nav=document.querySelector('nav'),item=nav.querySelector('.active')
  nav.style.setProperty('--visible',item?'1':'0')
  if(item){
   nav.style.setProperty('--start',item.offsetLeft+'px')
   nav.style.setProperty('--width',item.offsetWidth+'px')
  }
 }
 // Let the thumb follow direct manipulation, then settle over the closest destination.
 const nav=document.querySelector('nav')
 let gesture=null
 nav.addEventListener('pointerdown',e=>{
  if(e.button||!e.isPrimary||!e.target.closest('button:not([data-a=search])'))return
  gesture={x:e.clientX,id:e.pointerId,drag:false}
 })
 nav.addEventListener('pointermove',e=>{
  if(!gesture||gesture.id!==e.pointerId)return
  if(!gesture.drag&&Math.abs(e.clientX-gesture.x)<6)return
  if(!gesture.drag){
   nav.setPointerCapture(e.pointerId)
   nav.classList.add('sliding')
   gesture.drag=true
  }
  const choices=[...nav.querySelectorAll('button:not([data-a=search])')]
  const x=e.clientX-nav.getBoundingClientRect().left
  const centre=b=>b.offsetLeft+b.offsetWidth/2
  const pos=Math.min(centre(choices.at(-1)),Math.max(centre(choices[0]),x))
  gesture.item=choices.reduce((a,b)=>Math.abs(centre(a)-pos)<Math.abs(centre(b)-pos)?a:b)
  nav.style.setProperty('--start',(pos-gesture.item.offsetWidth/2)+'px')
 })
 function release(e){
  if(!gesture||gesture.id!==e.pointerId)return
  const {drag,item}=gesture
  gesture=null
  nav.classList.remove('sliding')
  if(drag&&item&&e.type==='pointerup'&&!item.classList.contains('active'))item.click()
  selectTab()
 }
 for(const name of ['pointerup','pointercancel','lostpointercapture'])nav.addEventListener(name,release)
 const observer=new ResizeObserver(entries=>{
  for(const {target:el} of entries){
   if(!el.isConnected)continue
   if(el.matches('nav'))selectTab()
   const w=el.offsetWidth,h=el.offsetHeight
   if(!w||!h||!lensSupport||el.matches('dialog')||w*h>180000)continue
   if(el.dataset.lensSize===w+'-'+h)continue
   el.dataset.lensSize=w+'-'+h
   lens(el,w,h)
  }
 })
 const observed=new Set()
 function attach(){
  for(const el of observed)if(!el.isConnected){
   observer.unobserve(el);observed.delete(el);fx.get(el)?.remove()
  }
  for(const el of document.querySelectorAll(selectors))if(!observed.has(el)){
   observed.add(el);observer.observe(el)
  }
  selectTab()
 }
 new MutationObserver(attach).observe(document.querySelector('nav'),{childList:true})
 attach()
 document.fonts.addEventListener('loadingdone',selectTab)
 let frame=0,last=null
 document.addEventListener('pointermove',e=>{
  if(reduced.matches||e.pointerType==='touch')return
  const el=e.target.closest(selectors)
  if(last!==el){
   if(last){last.style.removeProperty('--light');last.style.removeProperty('--angle');last.style.removeProperty('--shine')}
   last=el
  }
  cancelAnimationFrame(frame)
  if(!el)return
  frame=requestAnimationFrame(()=>{
   const b=el.getBoundingClientRect()
   const x=(e.clientX-b.left)/b.width,y=(e.clientY-b.top)/b.height
   el.style.setProperty('--light',100*x+'% '+100*y+'%')
   el.style.setProperty('--angle',125+80*(x-.5)+20*(y-.5)+'deg')
   el.style.setProperty('--shine',Math.round(x*100)+'% '+(y<.5?'0%':'100%'))
  })
 },{passive:true})
})()
