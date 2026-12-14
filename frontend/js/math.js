// Lightweight math & prose formatter: uses local KaTeX if loaded, else safe clean typographic rendering.
const renderRich=(()=>{
 const symbols={
  '\\int':'∫','\\iint':'∬','\\sum':'∑','\\prod':'∏','\\lim':'lim','\\infty':'∞',
  '\\xi':'ξ','\\alpha':'α','\\beta':'β','\\gamma':'γ','\\delta':'δ','\\epsilon':'ε','\\varepsilon':'ε',
  '\\theta':'θ','\\lambda':'λ','\\mu':'μ','\\pi':'π','\\sigma':'σ','\\phi':'φ','\\omega':'ω',
  '\\Delta':'Δ','\\Sigma':'Σ','\\Omega':'Ω','\\Phi':'Φ',
  '\\le':'≤','\\leq':'≤','\\ge':'≥','\\geq':'≥','\\neq':'≠','\\ne':'≠','\\approx':'≈','\\equiv':'≡',
  '\\to':'→','\\rightarrow':'→','\\Rightarrow':'⇒','\\leftrightarrow':'↔','\\iff':'⇔',
  '\\cdot':'·','\\times':'×','\\div':'÷','\\pm':'±','\\mp':'∓','\\in':'∈','\\notin':'∉','\\subset':'⊂',
  '\\forall':'∀','\\exists':'∃','\\partial':'∂','\\nabla':'∇','\\prime':'′','\\quad':' ','\\qquad':'  ',
  '\\left':'','\\right':'','\\,':' ','\\;':' ','\\!':''
 }
 function fallbackTex(expr){
  let s=expr.trim()
  for(let k=0;k<3;k++){
   s=s.replace(/\\frac\{([^{}]+)\}\{([^{}]+)\}/g,'($1)/($2)')
   s=s.replace(/\\sqrt\{([^{}]+)\}/g,'√($1)')
   s=s.replace(/\\text\{([^{}]+)\}/g,'$1')
   s=s.replace(/\\mathrm\{([^{}]+)\}/g,'$1')
   s=s.replace(/\\mathbf\{([^{}]+)\}/g,'$1')
  }
  for(const [cmd,sym] of Object.entries(symbols))s=s.split(cmd).join(sym)
  s=s.replace(/\^\{([^{}]+)\}/g,'<sup>$1</sup>').replace(/\^([A-Za-z0-9′*+-])/g,'<sup>$1</sup>')
  s=s.replace(/_\{([^{}]+)\}/g,'<sub>$1</sub>').replace(/_([A-Za-z0-9])/g,'<sub>$1</sub>')
  return s.replace(/[{}]/g,'')
 }
 function texToHtml(expr,display){
  const clean=expr.trim()
  if(!clean)return ''
  if(window.katex?.renderToString){
   try{
    return window.katex.renderToString(clean,{displayMode:display,throwOnError:false,strict:false})
   }catch{}
  }
  const body=fallbackTex(esc(clean))
  return display?'<div class="mathDisplay">'+body+'</div>':'<span class="mathInline">'+body+'</span>'
 }
 function formatSegment(text){
  const pattern=/(\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)|\$(?!\d[\d.,]*(?:\s|$))[^$\n]{1,180}\$)/g
  let out='',last=0,m
  while((m=pattern.exec(text))!==null){
   if(m.index>last)out+=esc(text.slice(last,m.index)).replace(/\n/g,'<br>')
   const tok=m[0]
   const display=tok.startsWith('$$')||tok.startsWith('\\[')
   const inner=tok.startsWith('$$')||tok.startsWith('\\[')||tok.startsWith('\\(')?tok.slice(2,-2):tok.slice(1,-1)
   out+=texToHtml(inner,display)
   last=pattern.lastIndex
  }
  if(last<text.length)out+=esc(text.slice(last)).replace(/\n/g,'<br>')
  return out
 }
 return s=>s?formatSegment(String(s)):''
})()
