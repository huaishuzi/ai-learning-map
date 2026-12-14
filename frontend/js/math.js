// Lightweight math & Markdown formatter: uses local KaTeX if loaded, else safe clean typographic rendering.
const richText=(()=>{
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

 const TOK='\uE000';
 function formatInline(value){
  let text=String(value??'');
  const tokens=[];
  const store=html=>{tokens.push(html);return TOK+'T'+(tokens.length-1)+'\uE001'};

  // Inline code first: symbols inside code must not be parsed as Markdown/math.
  text=text.replace(/`([^`\n]+)`/g,(_,code)=>store('<code>'+esc(code)+'</code>'));

  // Math expressions (same accepted delimiters as before).
  const mathPattern=/(\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)|\$(?!\d[\d.,]*(?:\s|$))[^$\n]{1,180}\$)/g;
  text=text.replace(mathPattern,tok=>{
   const display=tok.startsWith('$$')||tok.startsWith('\\[');
   const inner=(tok.startsWith('$$')||tok.startsWith('\\[')||tok.startsWith('\\('))?tok.slice(2,-2):tok.slice(1,-1);
   return store(texToHtml(inner,display));
  });

  text=esc(text).replace(/\n/g,'<br>');

  // Links: only http(s) URLs, and the URL itself is already HTML-escaped.
  text=text.replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g,'<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
  // Emphasis. Placeholders and link markup are left intact.
  text=text.replace(/\*\*([^\n]+?)\*\*/g,'<strong>$1</strong>');
  text=text.replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g,'$1<em>$2</em>');

  return text.replace(/\uE000T(\d+)\uE001/g,(_,index)=>tokens[+index]);
 }

 function renderBlocks(value){
  const lines=String(value??'').replace(/\r\n?/g,'\n').split('\n');
  const out=[];
  let i=0;

  const fenceMatch=line=>/^\s*(```|~~~)\s*([\w-]*)\s*$/.exec(line);
  const headingMatch=line=>/^\s*(#{1,6})\s+(.*)$/.exec(line);
  const ruleMatch=line=>/^\s*([-*_])(?:\s*\1){2,}\s*$/.test(line);
  const quoteMatch=line=>/^\s*>\s?/.test(line);
  const listMatch=line=>{
   let m=/^\s*(\d+)[.)]\s+(.*)$/.exec(line);
   if(m)return {ordered:true,number:+m[1],text:m[2]};
   m=/^\s*[-*+]\s+(.*)$/.exec(line);
   if(m)return {ordered:false,text:m[1]};
   return null;
  };
  const blockStart=line=>!line.trim()||!!(fenceMatch(line)||headingMatch(line)||ruleMatch(line)||quoteMatch(line)||listMatch(line));

  while(i<lines.length){
   const line=lines[i];
   if(!line.trim()){i++;continue;}

   const fence=fenceMatch(line);
   if(fence){
    const marker=fence[1],lang=fence[2]||'';
    i++;
    const code=[];
    while(i<lines.length){
     if(lines[i].trim().startsWith(marker)){i++;break;}
     code.push(lines[i]);i++;
    }
    out.push('<pre class="mdCode"><code'+(lang?' class="language-'+esc(lang)+'"':'')+'>'+esc(code.join('\n'))+'</code></pre>');
    continue;
   }

   const heading=headingMatch(line);
   if(heading){
    const level=heading[1].length;
    out.push('<h'+level+'>'+formatInline(heading[2])+'</h'+level+'>');
    i++;continue;
   }

   if(ruleMatch(line)){out.push('<hr>');i++;continue;}

   const list=listMatch(line);
   if(list){
    const ordered=list.ordered;
    const items=[];
    let current=null;
    while(i<lines.length){
     const item=listMatch(lines[i]);
     if(item&&item.ordered===ordered){
      if(current!==null)items.push(current);
      current=item.text;i++;continue;
     }
     if(!lines[i].trim()){
      // Allow loose lists: skip blank lines only when the next non-blank line
      // is another item of the same list.
      let next=i;
      while(next<lines.length&&!lines[next].trim())next++;
      const nextItem=next<lines.length?listMatch(lines[next]):null;
      if(nextItem&&nextItem.ordered===ordered){i=next;continue;}
      break;
     }
     if(item||fenceMatch(lines[i])||headingMatch(lines[i])||ruleMatch(lines[i])||quoteMatch(lines[i]))break;
     current=(current===null?'':current+'\n')+lines[i];i++;
    }
    if(current!==null)items.push(current);
    const tag=ordered?'ol':'ul';
    out.push('<'+tag+'>'+items.map(text=>'<li>'+formatInline(text)+'</li>').join('')+'</'+tag+'>');
    continue;
   }

   if(quoteMatch(line)){
    const quote=[];
    while(i<lines.length&&quoteMatch(lines[i])){
     quote.push(lines[i].replace(/^\s*>\s?/,''));
     i++;
    }
    out.push('<blockquote>'+renderBlocks(quote.join('\n'))+'</blockquote>');
    continue;
   }

   const para=[];
   while(i<lines.length){
    if(!lines[i].trim())break;
    if(para.length&&blockStart(lines[i]))break;
    para.push(lines[i]);i++;
   }
   out.push('<div class="mdParagraph">'+formatInline(para.join('\n'))+'</div>');
  }
  return out.join('\n');
 }

 return {inline:formatInline,block:renderBlocks};
})();

const renderRich=s=>s?richText.inline(s):'';
const renderMarkdown=s=>s?richText.block(s):'';
