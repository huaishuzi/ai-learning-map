const activeBook=window.studioLibrary?.active||book
const isPrimer=activeBook===book, bookId=activeBook.meta.id||'primer', pageCount=activeBook.meta.pages
const assetURL=id=>'/books/'+id+'/'
const storagePrefix=id=>'learning.studio.v1.'+(id==='primer'?'':id+'.')
const $=s=>document.querySelector(s),{topics,entries,areas}=activeBook
const byNum=Object.fromEntries(entries.map(e=>[e.number,e]))
const owner=e=>topics.findIndex(t=>t.id===e?.topic_id)
const library=isPrimer?[
[26,'地址与指针','指针究竟存了什么？','指针保存地址，解引用访问地址对应的对象。','int n = 7; int *p = &n;\n这里 p 保存 n 的地址，*p 读到 7。执行 *p = 9 后，n 也变成 9。','指针|地址|解引用'],
[27,'数组边界','数组下标为什么从零开始？','下标表示相对于首元素的偏移。','a[i] 等价于 *(a + i)。第一个元素与自身的距离为零，所以长度为 n 的数组最后一个有效下标是 n − 1。','下标|数组越界|边界'],
[23,'参数传递','函数可以改变实参吗？','C 按值传参，传地址可修改它指向的对象。','形参是实参值的副本。传入 &n 后，函数可以通过 *p 修改 n，但给 p 本身重新赋值只会改变这份副本。','值传递|改变实参|修改实参|参数传递'],
[31,'指针运算','为什么指针加一不一定移动一个字节？','指针加一会移向下一个同类型元素。','对 int 数组中的 int *p，p + 1 跨过 sizeof(int) 字节。可以形成尾后指针，但不能解引用它。','加一|指针运算|尾后|末尾|p\\+1'],
[36,'字符串存储','字符串为什么要有结束符？','空字符标记 C 字符串的终点。','char s[] = "abc"; 占 4 个字节，最后一个是空字符。没有结束符时调用 strlen 可能越界读取，行为未定义。','结束符|字符串|空字符|\\\\0'],
[29,'数组与指针','数组名就是指针吗？','数组和指针是不同的类型。','数组包含一段连续的元素。在大多数表达式里，数组名会转换成指向首元素的指针。在 sizeof a 和 &a 中则不会发生这种转换。','数组名|退化|数组和指针|数组与指针'],
[30,'数组传参','为什么数组传入函数后 sizeof 变小了？','数组形参会调整为指针，sizeof 得到指针的大小。','假设 int 占 4 字节，指针占 8 字节。\n\nint a[10];\n在定义处 sizeof a 是 40。传给 void f(int a[]) 后，形参实际为 int *a，sizeof a 是 8。具体字节数取决于平台。','传入|传进|数组传参|形参|变小|传给|传到|sizeof.*函数','10.4'],
[30,'显式传递长度','那怎样在函数里得到数组长度？','在调用处计算元素个数，作为独立参数传入。','int a[10];\nsize_t n = sizeof a / sizeof a[0];\nf(a, n);\n\n函数声明为 void f(int *a, size_t n)。这个计算只在 a 仍为数组时适用。','数组长度|传长度|几个元素|元素个数|数组.*大小','10.4.1'],
[38,'strlen 与 sizeof','strlen 和 sizeof 有什么区别？','strlen 统计首个空字符前的字节数，sizeof 给出对象或类型的大小。','char s[10] = "abc";\nstrlen(s) 是 3，sizeof s 是 10。换成 char *p = s，sizeof p 得到的是指针大小。','strlen|字符串长度','11.5.1'],
[12,'sizeof','sizeof 是函数吗？','sizeof 是运算符，结果类型是 size_t。','它给出操作数类型所占的字节数。类型名需要括号，例如 sizeof(int)。普通表达式可写 sizeof x。','sizeof','5.3.1'],
[33,'指向数组的指针','int (*p)[2] 和 int *p[2] 差在哪？','括号决定 p 是指针还是数组。','前者是指向含两个 int 的数组的指针，后者是由两个 int 指针组成的数组。','指针数组|数组指针|\\(\\*p\\)','10.7.1'],
[42,'动态内存','malloc 分配的内存何时释放？','动态分配的内存使用完毕后应由程序释放。','int *p = malloc(10 * sizeof *p);\n先检查 p 是否为空，使用结束后调用 free(p)。避免重复释放和释放后访问。','malloc|free|动态内存|内存泄漏'],
[40,'静态局部变量','为什么局部变量能保留上次的值？','static 局部变量具有静态存储期。','函数内部的 static int count; 只初始化一次。作用域限制可见范围，存储期决定对象存在多久。','static|静态|局部变量','12.1.6'],
[21,'输入缓冲','读完数字为什么会读到换行？','格式化读取数字可能把换行留在输入流里。','scanf("%d", &n) 遇到换行会停止匹配。若下一次需要跳过空白，可用 scanf(" %c", &ch)，并检查返回值。','换行|scanf|缓冲','8.5.2'],
[53,'位掩码','如何只清除某一位？','对目标位取反掩码，再与原值相与。','对 unsigned int x，x &= ~(1u << k) 会清除第 k 位。k 从零开始且须小于该类型的位宽。','清除|掩码|位运算','15.3']
]:[]
function lesson(k){
 const [i,title,q,summary,detail,,ref]=library[k]
 return {i,title,q,summary,answer:summary+'\n\n'+detail,ref:ref||topics[i].refs[0],k}
}
let scope='personal',historyList,notes,mastered,auth=null,busy=false
const AUTH_SESSION_KEY='learning.studio.auth.v1'
function saveAuthSession(a){
 auth=a
 try{if(a)sessionStorage.setItem(AUTH_SESSION_KEY,JSON.stringify(a));else sessionStorage.removeItem(AUTH_SESSION_KEY)}catch{}
}
function loadAuthSession(){
 try{
  const saved=JSON.parse(sessionStorage.getItem(AUTH_SESSION_KEY)||'null')
  if(!saved?.base||!saved?.token)return null
  auth=saved
  if(saved.subjects?.length){
   const title=window.studioLibrary?.active?.meta?.book||'C Primer Plus'
   const match=saved.subjects.find(s=>s.name===title)
   if(match){auth.subject=match.id;auth.name=match.name}
  }
  return auth
 }catch{return null}
}
loadAuthSession()
function localStorageSafe(key,value){
 try{if(value===undefined)return localStorage.getItem(storagePrefix(bookId)+key);localStorage.setItem(storagePrefix(bookId)+key,value);return true}catch{if(value!==undefined)alert('无法保存到本机，请检查浏览器存储权限。')}
}
function loadData(){
 const data=JSON.parse(localStorageSafe(scope)||'null')
 historyList=data?.list??(scope==='sample'?[0,1,2,3,4,5].map(k=>({...lesson(k),seed:true})):[])
 notes=data?.notes||{};mastered=data?.mastered||{}
}
loadData()
const persist=()=>localStorageSafe(scope,JSON.stringify({list:historyList,notes,mastered}))
const related=i=>historyList.filter(r=>r.i===i&&!r.removed)
function match(q,prev){
 if(!isPrimer)return
 const exact=library.findIndex(r=>r[2]===q)
 if(exact>=0)return exact
 if(prev?.i===30&&/长度|怎么办|怎么做|怎么写|解决|如何|例子|举例/.test(q))return 7
 if(prev?.i===38&&/例子|指针|举例/.test(q))return 9
 return [10,8,7,6,9,11,12,13,14,5,4,3,2,1,0].find(k=>new RegExp(library[k][5],'i').test(q))
}
function suggestTopic(s){
 return topics.map((t,i)=>[i,Math.max(0,...[t.title,...t.keywords.split(' ')].filter(w=>w.length>1&&s.toLowerCase().includes(w.toLowerCase())).map(w=>w.length))]).sort((a,b)=>b[1]-a[1]).find(a=>a[1])?.[0]??-1
}
async function askQuestion(q,prev,excerpt="",opts={}){
 let retrieved={passages:[],elapsedMs:0}
 try{
  if(typeof rag!=='undefined')retrieved=await rag.retrieve(q+' '+excerpt,{topK:3,boostPages:[typeof pageNum==='number'?pageNum:1,typeof focusId==='number'&&typeof sourcePage==='function'?sourcePage(focusId):1]})
 }catch{}
 const k=match(q,prev)
 if(!auth){
  if(k==null)return {q,i:-1,answer:'离线示例暂时无法解答这个问题。请连接项目后端。',removed:true,citations:retrieved.passages.slice(0,2).map(p=>({page:p.page,snippet:p.snippet||p.text,verified:false})),ragPassages:retrieved.passages,ragMs:retrieved.elapsedMs}
  const base=lesson(k)
  return {...base,q,offline:true,citations:retrieved.passages.slice(0,2).map(p=>({page:p.page,snippet:p.snippet||p.text,verified:false})),ragPassages:retrieved.passages,ragMs:retrieved.elapsedMs}
 }
 const context=prev?'上轮问题：'+prev.q.slice(0,150)+'\n上轮要点：'+(prev.summary||'').slice(0,200)+'\n本轮问题：':''
 const passagesPayload=retrieved.passages.map(p=>({page:p.page,text:p.text.slice(0,750),score:p.score}))
 const fullQuestion=context+excerpt+q+'\n若问题暴露出具体理解困难，请在解答后单独写一行「诊断追问：」并提出一个不超过80字的简短问题来区分可能原因。普通问题省略这一行。请在解答正文末尾、归类信息之前另起两行，分别写「知识标题：」和「学习要点：」，提炼本轮核心概念和一条独立可读的结论。'
 let rawAnswer='',nodeName='',qaId=0,isMock=false,citations=[]
 try{
  const res=await fetch(auth.base+'/qa/ask/stream',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+auth.token},body:JSON.stringify({subject_id:auth.subject,question:fullQuestion,passages:passagesPayload}),signal:AbortSignal.timeout(65000)})
  if(!res.ok||!res.body)throw Error('stream_'+res.status)
  const reader=res.body.getReader(),dec=new TextDecoder()
  let buf='',curEvent='message'
  while(true){
   const {done,value}=await reader.read()
   if(done)break
   buf+=dec.decode(value,{stream:true})
   const lines=buf.split('\n');buf=lines.pop()||''
   for(const line of lines){
    const s=line.replace(/\r$/,'')
    if(!s){curEvent='message';continue}
    if(s.startsWith('event:')){curEvent=s.slice(6).trim();continue}
    if(s.startsWith('data:')){
     const payload=JSON.parse(s.slice(5).trim()||'{}')
     if(curEvent==='message'&&payload.delta){rawAnswer+=payload.delta;opts.onDelta?.(rawAnswer)}
     else if(curEvent==='done'){qaId=payload.qa_id;nodeName=payload.node_name||'';citations=payload.citations||[];isMock=!!payload.mock}
     else if(curEvent==='error')throw Error(payload.message||'流式处理失败')
    }
   }
  }
 }catch(streamErr){
  if(String(streamErr.message||'').startsWith('stream_4'))throw Error('问答请求失败 ('+streamErr.message.slice(7)+')，请检查登录和学科配置。')
  const res=await fetch(auth.base+'/qa/ask',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+auth.token},body:JSON.stringify({subject_id:auth.subject,question:fullQuestion,passages:passagesPayload}),signal:AbortSignal.timeout(60000)})
  if(!res.ok)throw Error('问答请求失败 ('+res.status+')，请检查登录和学科配置。')
  const data=await res.json()
  isMock=!!data.mock
  rawAnswer=data.answer
  nodeName=data.classification?.node_name||''
  qaId=data.qa_id
  citations=data.citations||[]
 }
 if(isMock)return {q,answer:'后端当前处于 Mock 模式，未生成真实解答。',i:-1,removed:true,citations,ragPassages:retrieved.passages,ragMs:retrieved.elapsedMs}
 let i=topics.findIndex(t=>t.title===nodeName)
 if(i<0)i=suggestTopic(q+' '+nodeName)
 const extra=rawAnswer.match(/(?:^|\n)[「* ]*知识标题[：:」* ]+([^\n]+)\n[「* ]*学习要点[：:」* ]+([^\n]+)/)
 const followup=rawAnswer.match(/(?:^|\n)[「* ]*诊断追问[：:」* ]+([^\n]+)/)?.[1]?.trim().slice(0,160)
 const fullAnswer=extra?rawAnswer.replace(extra[0],'').trim()||extra[2]:rawAnswer
 const answer=followup?fullAnswer.replace(/(?:^|\n)[「* ]*诊断追问[：:」* ]+[^\n]+/,'').trim():fullAnswer
 const summary=extra?.[2]?.trim()||answer.split(/(?<=[。！？])/).find(s=>s.trim().length>9)?.trim().slice(0,160)||rawAnswer.slice(0,150)
 return {q,answer,followup,summary,title:extra?.[1]?.trim().slice(0,45)||q.slice(0,28),i,removed:i<0,qa:qaId,citations,ragPassages:retrieved.passages,ragMs:retrieved.elapsedMs}
}
