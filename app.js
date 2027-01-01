'use strict';
(()=>{
 const $=id=>document.getElementById(id), q=s=>document.querySelectorAll(s);
 const proof=window.PPProof, params=new URLSearchParams(location.search);
 let zh=params.get('lang')?params.get('lang')==='zh':/^zh/i.test(navigator.language), task, plan, worker, current, draft, md;
 const t=(en,cn)=>zh?cn:en;
 const el=(tag,cls='',content)=>{const e=document.createElement(tag);e.className=cls;if(content!=null)e.textContent=content;return e};
 const a=(txt,url,cls='')=>{const x=el('a',cls,txt);x.href=url;x.target='_blank';x.rel='noopener noreferrer';return x};
 const btn=(txt,fn,cls='')=>{const b=el('button',cls,txt);b.type='button';b.onclick=fn;return b};
 function initLang(){
  document.documentElement.lang=zh?'zh-CN':'en';
  document.title=t('PropParity · API documentation check','PropParity · API 文档检查');
  for(const d of q('[data-en]'))d.textContent=t(d.dataset.en,d.dataset.zh);
  $('lang').textContent=t('简体中文','English');
  $('url').placeholder=t('Public GitHub repository or pull request','公开 GitHub 仓库或 PR 地址');
  $('instructions').replaceChildren();
  for(const [head,body] of [
   [t('Replay a real change','重放真实修复'),t('The opening report is a recorded comparison of RSuite #5125 and its first parent. Switch sides to see which argument moved. Recheck runs the three pinned Button files here. This is a maintainer replay by PropParity, not evidence of adoption by RSuite.','首屏使用 RSuite #5125 合并前后的实测记录。切换两侧查看参数变化，点复验可在浏览器运行固定的三个 Button 文件。回放由 PropParity 维护者完成，尚无 RSuite 接入证明。')],
   [t('Public GitHub links','公开 GitHub 链接'),t('Choose a component on the default branch or compare a PR head with its merge base. The initial list uses names, folders and platform hints. For a selected component we also follow direct relative type references and one explicit named re-export from an index file. Alias paths and changes only in shared dependencies can be missed. Each side allows 16 source files, 512 KiB per file, 2 MiB total.','用仓库链接选择默认分支上的组件，或用 PR 链接比较分支头与共同祖先。先按名称、目录和平台筛选，再查找所选组件引用的相对路径类型声明，以及入口文件的一层具名导出。路径别名、仅改共享依赖的 PR 可能漏检。每侧最多 16 份源码，单文件 512 KiB，总计 2 MiB。')],
   [t('Local files','本地文件'),t('Use one source file and two Markdown tables for the same component. The callback shortcut only compares unambiguous named arguments in TypeScript. The full check loads about 23 MB of code on first use, including TypeScript and Python compiled for the browser. No project scripts are executed.','请提供同一个组件的源码和两份 Markdown 文档。快捷模式只比对 TypeScript 中能确定的回调参数名顺序。全部规则首次运行加载约 23 MB 的浏览器运行库，包含 TypeScript 和 Python。检查过程不运行项目脚本。')],
   [t('Reading results','如何解读结果'),t('No finding is not a guarantee. Fields, types and defaults have separate coverage. Counts apply to the selected files. A warning can also disappear when a table is removed or no longer linked. Check each source before editing.','没有提示不代表全部正确。字段、类型和默认值的检查范围各不相同。表格被删除或失去关联时，提示也会消失。修改前请对照源码。')],
   [t('Data & downloads','数据和下载'),t('The site fetches its own assets from GitHub Pages. Only a submitted public link requests metadata and selected text from GitHub API and raw.githubusercontent.com without credentials. These services may log requests. Local source stays in memory. Reports can contain names, file paths and values. Review them before sharing. No tracking or sign-in.','网页从 GitHub Pages 加载自身资源。提交公开链接后，浏览器会匿名向 GitHub API 和 raw.githubusercontent.com 请求元数据与所选文本，服务方可能记录请求。本地源码仅在内存中处理。导出的报告含名称、文件路径和字段值，分享前请先检查。无需登录，无跟踪脚本。')]
  ])$('instructions').append(el('h3','',head),el('p','',body));
  $('instructions').append(a(t('Inspect the engine ↗','查看引擎源码 ↗'),'https://github.com/a1729066318-dev/PropParity/tree/v0.7.0'),el('span','','　'),a(t('Report a problem ↗','反馈问题 ↗'),'https://github.com/a1729066318-dev/PropParity/issues'));
 }
 function setMode(local){
  cancel();$('error').hidden=true;if(current.kind!=='saved'&&local!==$('githubForm').hidden)markStale();
  $('byText').setAttribute('aria-pressed',String(local));$('byUrl').setAttribute('aria-pressed',String(!local));
  $('githubForm').hidden=local;$('textForm').hidden=!local;
  $('scan').classList.toggle('local',local);
  if(local&&!draft)loadDraft();
 }
 const fields=['source','en','zh'];
 function editorNames(){return [t('Source code','组件源码'),t('English Markdown','英文 Markdown'),t('Chinese Markdown','中文 Markdown')]}
 for(const [i,k] of fields.entries()){
  const block=el('div'),bar=el('div','edhead'),title=el('label','editorLabel'),open=el('label','open');
  title.htmlFor='edit-'+k;
  const picker=el('input');picker.type='file';picker.id='pick-'+k;picker.accept=i?'.md,.mdx':'.ts,.tsx,.vue,.js,.jsx';
  const label=el('span','choose');
  open.append(label,picker);bar.append(title,open);
  const area=el('textarea');area.id='edit-'+k;area.rows=8;area.spellcheck=false;area.autocomplete='off';area.maxLength=524288;
  area.oninput=dirty;
  picker.onchange=async()=>{
   const f=picker.files[0];picker.value='';if(!f)return;
   try{
    if(f.size>524288)throw Error('size');
    const text=new TextDecoder('utf-8',{fatal:true}).decode(await f.arrayBuffer());
    if(text.includes('\0'))throw Error('binary');
    if(!i){
     const ext=f.name.split('.').pop().toLowerCase();
     if(!['ts','tsx','vue','js','jsx'].includes(ext))throw Error('files');
     $('type').value=ext;
     const stem=f.name.replace(/\.[^.]+$/,'');
     if(/^[A-Za-z][A-Za-z0-9_-]{0,53}$/.test(stem)&&stem!=='index')$('name').value=stem;
    }
    dirty();area.value=text;
   }catch(e){fail(e.message==='size'?'size':'files')}
  };
  block.append(bar,area);$('editors').append(block);
 }
 function loadDraft(clear=false){
  dirty();draft=true;
  if(clear&&['local','fast'].includes(current.kind)){current={kind:'saved',after:false};markStale(false);render()}
  $('name').value=clear?'':'Button';$('type').value='tsx';
  const source='export interface ButtonProps {\n  disabled?: boolean;\n  onToggle?: (active: boolean, event: React.MouseEvent) => void;\n}';
  const doc=(names)=>'## Button Props\n\n| Property | Type |\n| --- | --- |\n| disabled | boolean |\n| onToggle | ('+names+') => void |';
  const example=[source,doc('active: boolean, event: MouseEvent'),doc('event: MouseEvent, active: boolean').replace('Property | Type','属性 | 类型')];
  fields.forEach((k,i)=>$('edit-'+k).value=clear?'':example[i]);
 }
 function editorLang(){
  q('.editorLabel').forEach((n,i)=>n.textContent=editorNames()[i]);
  q('.choose').forEach(n=>n.textContent=t('Open file','选取文件'));
 }
 function fail(reason,until){
  const messages={
   address:['Paste a public github.com/owner/repository or /pull/123 link.','请粘贴 GitHub 公开仓库或 PR 地址，例如 github.com/rsuite/rsuite/pull/5125。'],
   missing:['GitHub could not find this public repository, revision or file. Try local files.','未找到公开仓库、提交或文件，请检查链接或改用本地文件。'],
   rate:['GitHub limited this anonymous request. Try the saved Button example or paste files to check them locally.','GitHub 限制了这次匿名请求。可先复验内置的 Button 案例，或粘贴文件在本地检查。'],
   partial:['GitHub did not return the full list of changed files. Try one component locally.','GitHub 没有返回完整改动列表，请用本地文件检查单个组件。'],
   size:['This selection exceeds the browser limit. Try three smaller files, each under 512 KiB.','所选内容超出浏览器限制，请改用三个小文件，每个不超过 512 KiB。'],
   tree:['GitHub returned an incomplete or very large file list. Choose local files instead.','仓库目录过大或信息不全，请改用本地文件。'],
   unpaired:['No clear match between translated docs and source. Paste the component files to check them directly.','没有找到可配对的多语言文档与组件源码，请直接选取或粘贴文件。'],
   unpairedPR:['No eligible component matched this PR. Changes outside paired tables need manual review.','未能为这个 PR 匹配到可检查的组件，请人工复核未配对的文档。'],
   files:['Use UTF-8 text in all three fields and a simple component name such as Button.','请填齐三份 UTF-8 文本，并输入 Button 这样的组件名。'],
   heavy:['Check stopped at the time limit. Try a smaller input or the callback shortcut.','已达到运行时间上限，请缩小输入或改用回调顺序检查。'],
   engine:['The full engine did not finish. Check the network and WebAssembly support, or try the callback shortcut.','完整引擎未能运行，请检查网络和 WebAssembly 支持，或改用回调顺序检查。'],
   name:['The callback shortcut requires TypeScript. Use all rules for Vue and JavaScript.','回调快捷模式只接受 TypeScript。Vue、JavaScript 请运行全部规则。'],
   binary:['This file contains binary data. Select plain UTF-8 text.','文件含二进制内容，请使用 UTF-8 纯文本。'],
   mismatch:['A response differs from the file recorded in Git. Reload the component list or paste the files.','下载内容与 Git 记录不符。请重新读取组件目录，或粘贴原文件。'],
   network:['Could not read the GitHub files. Check your connection or paste the three files.','未能读取 GitHub 文件，请检查网络或粘贴三份文件。']
  };
  const eta=reason==='rate'&&until?t(' Try again after ',' 可在本机时间 ')+new Date(until).toLocaleTimeString(zh?'zh-CN':'en',{hour:'2-digit',minute:'2-digit',second:'2-digit',timeZoneName:'short'})+t('.',' 后再试。'):'';
  $('error').textContent=t(...(messages[reason]||messages.network))+eta+' '+t('No new report was generated.','未生成新报告。');
  $('error').hidden=false;
 }
 function busy(active){
  $('progress').hidden=!active;
  for(const k of ['go','runGroup','scanText','quick','lang','catalog'])$(k).disabled=active;
  for(const b of q('#report button'))b.disabled=active;
  if(active)$('progress').scrollIntoView({block:'nearest'});
 }
 function cancel(){task?.abort();task=null;busy(false)}
 function markStale(value=true){
  $('stale').hidden=!value;
  for(const d of q('.downloads')){d.open=false;d.hidden=value}
 }
 function prompt(){
  let demo=false;
  try{const u=PPRepo.parseURL($('url').value);demo=u.repo.toLowerCase()===proof.repo&&u.pr==='5125'}catch{}
  $('prompt').textContent=plan?.snapshot?t('RSuite · 746c8a5 · Pinned component index','RSuite · 746c8a5 · 已固定组件目录'):
    demo?t('Pinned example · Or paste a public GitHub link','当前为固定案例，也可粘贴其他公开仓库或 PR 链接'):
    t('Public links · One component per check','公开链接 · 每次检查一个组件');
  $('go').hidden=!!plan&&!$('picker').hidden;
 }
 function dirty(){cancel();$('error').hidden=true;plan=null;$('picker').hidden=true;prompt();if(current.kind!=='saved')markStale()}
 function stage(msg){$('stage').textContent=msg}
 async function start(fn){
  cancel();$('error').hidden=true;const controller=task=new AbortController();busy(true);
  try{await fn(controller.signal)}catch(e){if(!controller.signal.aborted){controller.abort();fail(e.message,e.until);$('error').scrollIntoView({block:'nearest'})}}
  finally{if(task===controller){task=null;busy(false)}}
 }
 async function evaluate(input,signal,source){
  if(signal.aborted)throw Error('cancel');
  stage(t('Loading the browser engine · 23 MB on first use','正在载入浏览器引擎 · 首次约 23 MB'));
  const w=new Worker('worker.js',{type:'module'});worker=w;
  const controller=new AbortController(),stop=()=>controller.abort();
  signal.addEventListener('abort',stop,{once:true});
  const timer=setTimeout(stop,90000);
  function request(data){
   return new Promise((resolve,reject)=>{
    const end=(value)=>{
     w.onerror=null;w.onmessage=null;
     controller.signal.removeEventListener('abort',onAbort);
     if(value)resolve(value);else reject(Error('engine'));
    };
    const onAbort=()=>end();
    if(controller.signal.aborted)return onAbort();
    controller.signal.addEventListener('abort',onAbort,{once:true});
    w.onerror=()=>end();w.onmessage=e=>{
     if(e.data.stage){stage(t('Matching document tables to declarations…','正在核对文档表格与源码声明…'));return}
     end(data.discover?e.data.requests:e.data.result);
    };
    w.postMessage(data);
   });
  }
  try{
   if(source){
    const expanded=await PPImports.collect(source.scope,source.choice,input,request,controller.signal,
      (n,m)=>stage(t('Reading referenced declarations','正在读取引用的声明')+' · '+n+' / '+m));
    Object.assign(input,expanded);
   }
   return await request({head:input.head,base:input.base});
  }catch(e){
   if(controller.signal.aborted)throw Error(signal.aborted?'cancel':'heavy');
   throw e;
  }finally{
   clearTimeout(timer);signal.removeEventListener('abort',stop);stop();w.terminate();
   if(worker===w)worker=null;
  }
 }
 function publish(report){
  current=report;markStale(false);render();
  $('report').focus({preventScroll:true});$('report').scrollIntoView({block:'nearest'});
 }
 const byPath=files=>files.map(f=>f.path);
 async function pinned(signal){
   stage(t('Reading the pinned Button files…','正在读取固定版本的 Button 文件…'));
   const obj=await fetch('evidence/rsuite-5125-evidence.json',{signal,credentials:'omit'}).then(r=>r.json());
   if(obj.head!==proof.head||obj.base!==proof.base)throw Error('engine');
   const cache=new Map();
   async function actual(info) {
    if(!/^[0-9a-f]{40}$/.test(info.blob))throw Error('engine');
    if(!cache.has(info.blob))cache.set(info.blob,fetch('evidence/'+info.blob+'.txt',{signal,credentials:'omit'}).then(r=>r.arrayBuffer()));
    const bytes=await cache.get(info.blob);
    const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),n=>n.toString(16).padStart(2,'0')).join('');
    if(hash!==info.sha256)throw Error('engine');
    return {path:info.path,body:new TextDecoder('utf-8',{fatal:true}).decode(bytes)};
   }
   const readSet=k=>Promise.all(fields.map(f=>actual(obj.files[k][f])));
   const [head,base]=await Promise.all([readSet('head'),readSet('base')]);
   const result=await evaluate({head,base},signal);
   const lost=result.removed?.[0]?.item;
   if(!lost||lost.kind!=='callback-order'||lost.field!==proof.field||result.removed.length!==1||
    result.issues.length||result.summary.linked_tables!==1||result.summary.parse_errors||result.base.parse_errors)throw Error('engine');
   const verified={};
   for(const k of fields){
    const old=obj.files.base[k],now=obj.files.head[k];
    const order=k==='source'?lost.expected:k==='en'?lost.other:lost.observed;
    const line=k==='source'?lost.source[1]:lost.lines[k==='en'?0:1];
    if(old.line!==line||fmt(order)!==fmt(old.order)||fmt(now.order)!==fmt(lost.expected))throw Error('engine');
    verified[k]={path:old.path,line,order,after:now.order};
   }
   publish({kind:'pinned',after:true,result,verified,paths:byPath(head)});
 }
 async function catalog(signal){
   const info=await fetch('evidence/rsuite-index.json',{signal,credentials:'omit'}).then(r=>r.json());
   if(info.repo!==proof.repo||info.head!==proof.head||!info.choices?.length)throw Error('missing');
   if(signal.aborted)return;
   if(current.kind!=='saved')markStale();
   plan={...info,snapshot:true};
   $('url').value='github.com/rsuite/rsuite';$('component').replaceChildren();
   options();$('picker').hidden=false;
   const i=plan.choices.findIndex(c=>c.label.toLowerCase()==='button');
   if(i>=0)$('component').value=i;
   prompt();$('component').focus();
 }
 async function selectChoice(signal){
  const scope=plan,c=scope.choices[Number($('component').value)];
  if(!c)throw Error('unpaired');
  stage(t('Reading component files…','读取所选组件…'));
   const input=await PPRepo.load(scope,c,signal,(n,m)=>{if(!signal.aborted)stage(t('Reading GitHub files','正在读取 GitHub 文件')+' · '+n+' / '+m)},true);
  const result=await evaluate(input,signal,scope.snapshot?null:{scope,choice:c});
  const dependencies=scope.snapshot?{head:c.dependencies}:input.dependencies;
  if(!signal.aborted)publish({kind:'github',repo:scope.repo,pr:scope.pr,label:c.label,sha:scope.head,base:input.base?scope.base:null,snapshot:!!scope.snapshot,paths:byPath(input.head),prior:input.base?byPath(input.base):[],dependencies,result});
 }
 function options(){
  if(!plan)return;
  const selected=$('component').value;
  $('component').replaceChildren();
  for(const [i,c] of plan.choices.entries()){
   const o=el('option','',c.label+'  ·  '+c.key+(c.blocked?t(' (too large)','（超限）'):''));
   o.value=i;o.disabled=c.blocked;$('component').append(o);
  }
  if(selected&&plan.choices[Number(selected)]&&!plan.choices[Number(selected)].blocked)$('component').value=selected;
 }
 async function find(signal){
  const input=$('url').value;plan=null;prompt();$('picker').hidden=true;$('component').replaceChildren();
  const identity=PPRepo.parseURL(input);
  if(identity.repo.toLowerCase()===proof.repo&&identity.pr==='5125')return pinned(signal);
  stage(t('Looking for bilingual API tables…','正在查找多语言 API 表格…'));
  const scope=await PPRepo.prepare(input,signal);if(signal.aborted)return;
  plan=scope;options();
  $('picker').hidden=scope.choices.length===1;prompt();
  if(scope.choices.length===1)await selectChoice(signal);else $('component').focus();
 }
 async function local(signal,fast){
  const name=$('name').value.trim(),ext=$('type').value;
  const files=Object.fromEntries(fields.map(k=>[k,$('edit-'+k).value]));
  if(!/^[A-Za-z][A-Za-z0-9_-]{0,53}$/.test(name)||Object.values(files).some(v=>!v.trim()||v.includes('\0')))throw Error('files');
  if(Object.values(files).some(v=>new TextEncoder().encode(v).length>524288))throw Error('size');
  if(fast){
   if(!ext.startsWith('ts'))throw Error('name');
   stage(t('Comparing argument order…','正在核对参数顺序…'));
   const out=await new Promise((resolve,reject)=>{
    const w=new Worker('quick.js'),timer=setTimeout(()=>end(null,'heavy'),6500);
    const stop=()=>end(null,'cancel');
    function end(value,reason){clearTimeout(timer);signal.removeEventListener('abort',stop);w.terminate();if(value)resolve(value);else reject(Error(reason||'files'))}
    signal.addEventListener('abort',stop,{once:true});
    w.onmessage=e=>end(e.data);w.onerror=()=>end();w.postMessage(files);
   });
   publish({kind:'fast',label:name,out});return;
  }
  const head=fields.map((k,i)=>({path:name+'/'+(i?'index.'+(i===1?'en-US':'zh-CN')+'.md':name+'.'+ext),body:files[k]}));
  const result=await evaluate({head},signal);
  publish({kind:'local',label:name,paths:byPath(head),result});
 }
 const fmt=v=>Array.isArray(v)?'('+v.join(', ')+')':String(v??'—');
 function download(name,data,type){
  const u=URL.createObjectURL(new Blob([data],{type}));
  const node=el('a');node.href=u;node.download=name;document.body.append(node);node.click();node.remove();setTimeout(()=>URL.revokeObjectURL(u),30000);
 }
 function stat(n,label){
   const line=el('div','stat');line.append(el('span','',label),el('strong','',n));return line;
 }
 function metaLink(box,repo,rev,p,line,label){
  const url=PPRepo.link(repo,rev,p,line);
  const loc=(label||p)+' · L'+line;
  box.append(url?a(loc+' ↗',url,'filelink'):el('span','filelink',loc));
 }
 function signature(label,key,order,p,line,context,wrong){
  const row=el('div','sig'+(wrong?' wrong':''));
  const select=el('div','legend');select.append(el('b','langmark '+key,key==='source'?'TS':key==='zh'?'中':'EN'),el('span','',label));
  const code=el('code','args');code.append('(');
  order.forEach((v,i)=>{if(i)code.append(', ');code.append(el('span',wrong?'badArg':'',v))});code.append(')');
  const file=el('div','sigfile');metaLink(file,context.repo,context.sha,p,line,p.split('/').pop());
  row.append(select,code,file);return row;
 }
 function controls(holder,archive){
  const buttons=el('div','toolbar');
  if(archive){
    const switcher=el('div','switch');
    for(const after of [false,true]){
     const b=btn(after?t('After fix','修复后'):t('Before fix','修复前'),()=>{current.after=after;render();$('phase'+Number(after)).focus({preventScroll:true})});
     b.id='phase'+Number(after);b.setAttribute('aria-pressed',String(after===current.after));switcher.append(b);
    }buttons.append(switcher);
  }else buttons.append(btn(t('View RSuite example','查看 RSuite 示例'),()=>publish({kind:'saved',after:false}),'linebtn'));
  const details=el('details','downloads'),toggle=el('summary','',t('Export ↓','导出报告 ↓'));
  const dl=el('div','dl');
  for(const [name,fn] of [
    ['Markdown',()=>download('propparity.md',PPExport.markdown(md,zh?'zh':'en'),'text/markdown;charset=utf-8')],
    ['JSON',()=>download('propparity.json',JSON.stringify({scope:md.scope,view:md,...current,...(archive?{repositoryReplay:proof}:{})},null,2),'application/json')],
    [t('Print / PDF','打印 / PDF'),()=>window.print()]
   ])dl.append(btn(name,()=>{details.open=false;fn()}));
  details.hidden=!$('stale').hidden;details.append(toggle,dl);buttons.append(details);holder.append(buttons);
 }
 function titleBlock(box,badge,title,url,archive){
  const heading=el('div','bar'),left=el('div','heading');
  const h=el('h2');h.append(url?a(title,url):document.createTextNode(title));
  left.append(el('span','eyebrow',badge),h);heading.append(left);controls(heading,archive);box.append(heading);
 }
 function card(title,flag,ok){
  const card=el('article','card issue'),row=el('div','issueTitle');
  row.append(el('h3','',title),el('span','flag '+(ok?'ok':'warn'),flag));card.append(row);return card;
 }
 function saved(box,layout,main,side){
  const after=current.after,run=current.kind==='pinned',f=run?current.verified:proof.files,rev=after?proof.head:proof.base;
  const title='RSuite   /   Button   #5125';
  const label=run?t('Browser recheck · 3 files','浏览器复验 · 3 个文件'):t('Recorded example · Merged PR','真实案例 · 已合并 PR');
  titleBlock(box,label,title,'https://github.com/rsuite/rsuite/pull/5125',true);
  const heading=after?t('Argument order matches','参数顺序已一致'):t('Arguments reversed','参数顺序颠倒');
  const c=card('Button.onToggle',heading,after);
  const desc=after?t('Both tables now list active first and event second, matching the TypeScript declaration.','中英文都将 active 放在第一位，event 放在第二位，与源码声明一致。'):t('The Chinese table puts the mouse event first. The first argument is the new active state.','中文文档把鼠标事件写在了前面。第一个参数应当是按钮的新激活状态。');
  c.append(el('p','desc',desc));
  const grid=el('div','siggrid');
  for(const [i,k]of fields.entries()){
    const item=f[k],order=k==='zh'&&after?item.after:item.order;
    grid.append(signature([t('Source','源码'),t('English','英文文档'),t('Chinese','中文文档')][i],k,order,item.path,item.line,{repo:proof.repo,sha:rev},!after&&k==='zh'));
  }
  const bottom=el('div','actionRow');
  bottom.append(a(t('View the one-line fix ↗','查看单行修复 ↗'),'https://github.com/rsuite/rsuite/commit/'+proof.head));
  if(!run)bottom.append(btn(t('Recheck 3 files','复验这 3 个文件'),()=>start(pinned),'linebtn'));
  else bottom.append(btn(t('View repository replay','查看全仓回放'),()=>publish({kind:'saved',after}),'linebtn'));
  c.append(grid,bottom);main.append(c);
  const r=run?(after?current.result.summary:current.result.base):(after?proof.forward:proof.reverse).summary;
  const scope=run?t('Button files','Button 文件'):t('Repository replay','全仓回放');
  const n=run?current.result.issues.length:proof.forward.existing+proof.forward.new;
  const countBefore=n+(run?current.result.removed.length:proof.forward.dropped);
  const counts=t('Findings before → after','修复前 → 修复后')+'　'+countBefore+' → '+n+t('',' 条');
  const note=run?t('Recomputed from SHA-256 verified files. Both snapshots use Button.tsx and two Markdown files.','已核对两侧文件的 SHA-256 并在本页计算。每侧只检查 Button.tsx 和两份文档。'):t('Recorded by PropParity using the CLI. RSuite merged the docs fix. Six older hints still need review.','由 PropParity 在本地全仓实测。RSuite 已合并文档修复，6 条历史提示仍需人工核对。');
  const cov=coverage(scope,r,counts,note);
  cov.append(a(t('Inspect evidence ↗','查看核验数据 ↗'),run?'evidence/rsuite-5125-evidence.json':'evidence/rsuite-5125.json','prooflink'));
  side.append(cov);
  const record=el('div','undertxt');
  record.append(el('span','',t('Merge comparison','合并对照')),a(proof.base.slice(0,8),'https://github.com/rsuite/rsuite/commit/'+proof.base),' → ',a(proof.head.slice(0,8),'https://github.com/rsuite/rsuite/commit/'+proof.head));
  if(run)record.append(el('span','engineTag',t('Computed in this tab','本页实算')));
  main.append(record);
  const position=f.zh.path+':'+f.zh.line;
  md={title,scope:label+' / '+scope+' / '+(after?t('After fix','修复后'):t('Before fix','修复前')),engine:'PropParity v0.7.0',revision:proof.base+' → '+proof.head,summary:counts+' · '+heading,rows:[{field:'onToggle',kind:heading,reference:fmt(f.source.order),observed:fmt(after?f.zh.after:f.zh.order),location:position,link:PPRepo.link(proof.repo,rev,f.source.path,f.source.line),documentLink:PPRepo.link(proof.repo,rev,f.zh.path,f.zh.line)}],notes:[note,desc,'https://github.com/rsuite/rsuite/pull/5125',r.linked_tables+' / '+r.paired_tables+' '+t('table pairs linked','表格对关联源码'),...['source','en'].map(k=>f[k].path+' L'+f[k].line+' '+fmt(f[k].order))]};
 }
 function coverage(scope,s,counts,note){
  const c=el('aside','card coverage');
  c.append(el('h3','',scope),el('p','counts',counts));
  const bar=el('div','meter'),m=el('progress');
  m.value=s.linked_tables;m.max=s.paired_tables||1;bar.append(stat(s.linked_tables+' / '+s.paired_tables,t('Table pairs linked','表格对关联源码')),m);
  c.append(bar,stat(s.matched_fields,t('Matched fields','匹配字段')),stat(s.type_checks,t('Type checks','类型核对')),stat(s.default_checks,t('Default checks','默认值核对')),el('p','note',note));return c;
 }
 function shortcut(box,main,side){
  const {out,label}=current;
  titleBlock(box,t('Local files · Callback order only','本地文件 · 仅核对回调顺序'),label,'',false);
  const n=out.rows.filter(row=>row.status==='mismatch').length;
  const warning=t('Only considers callbacks with the same named arguments in all three files. The skipped count covers recognized candidates only.','只比较三处都出现、参数名集合一致的回调。跳过数仅包括已识别的候选。');
  const aside=el('aside','card coverage');aside.append(el('h3','',t('Quick check','快捷检查')),stat(out.rows.length,t('Compared','可比回调')),stat(n,t('Mismatched','顺序不同')),stat(out.skipped,t('Skipped','已跳过')),el('p','note',warning));side.append(aside);
  if(!out.rows.length)main.append(el('div','card empty',t('No comparable callbacks. Try the full engine or check the table headings.','未找到可比回调，请运行全部规则或检查表头。')));
  md={title:label,scope:t('Local files','本地文件'),engine:'PropParity / callback order only',revision:'—',summary:n+' / '+out.rows.length+' '+t('mismatched','顺序不同'),rows:[],notes:[warning]};
  for(const item of out.rows.slice(0,100)){
   const match=item.status==='match',c=card(item.field,match?t('Names in order','顺序一致'):t('Review order','复核顺序'),match);
   for(const [i,k]of fields.entries()){
    const {line,params}=item[k];
    c.append(signature(editorNames()[i],k,params,k,line,{},item.sides.includes(k)));
    if(item.sides.includes(k))md.rows.push({field:item.field,kind:'callback-order',reference:fmt(item.source.params),observed:fmt(params),location:k+' L'+line});
   }main.append(c);
  }
  if(out.rows.length>100)main.append(el('p','note',t('Showing the first 100. Download JSON for all rows.','仅显示前 100 条，请下载 JSON 查看全部。')));
 }
 const kinds={'callback-order':['Argument order','回调顺序'],'type-shape':['Type mismatch','类型形式差异'],'default-value':['Default mismatch','默认值不同'],'possible-omission':['Possible omission','可能遗漏'],'shared-spelling-hint':['Check spelling','复核拼写'],'different-name':['Name mismatch','字段名不同'],'repeated-name':['Repeated name','字段重复']};
 function full(box,main,side){
  const {kind,repo,pr,sha,base,paths,label,result:r}=current,s=r.summary;
  const title=repo?repo+(pr?' #'+pr:'')+' / '+label:label;
  const scope=kind==='local'?t('Local component','本地组件'):current.snapshot?t('Pinned snapshot','固定快照')+' · '+sha.slice(0,8):base?t('PR · One component','PR · 单个组件'):t('Selected component','所选组件');
  titleBlock(box,scope,title,repo?'https://github.com/'+repo+(pr?'/pull/'+pr:''):'',false);
  const note=t('Counts cover the selected files. Other imports and unsupported types may be missed.','只统计本次所选文件。未随附的引用和不支持的类型可能漏检。');
  const count=r.added? t(r.added.length+' new · '+r.existing+' existing · '+r.removed.length+' removed','新增 '+r.added.length+' · 保留 '+r.existing+' · 消失 '+r.removed.length):r.issues.length+t(r.issues.length===1?' finding':' findings',' 条提示');
  const caveats=[note];
  const dep=current.dependencies?.head,prior=current.dependencies?.base;
  const more=dep?.files?.length||0,earlier=prior?.files?.length||0;
  const skipped=(dep?.skipped||0)+(prior?.skipped||0);
  const concerns=r.tables.filter(row=>row.review);
  const concernFields=concerns.reduce((n,row)=>n+row.fields,0);
  if(more||earlier)caveats.push(base
    ?t('Referenced files added to the base and head selections ' +earlier+' → '+more+'.','由引用补入的源码文件，基线 '+earlier+' 份，当前 '+more+' 份。')
    :t('Followed references to '+more+' additional source file(s).','沿引用补入 '+more+' 份源码。'));
  if(skipped)caveats.push(t('Skipped '+skipped+' relative reference(s) across the selection.','本次选择中有 '+skipped+' 条相对引用未能继续解析。'));
  if(concerns.length)caveats.unshift(t('Review the source of '+concernFields+' matched field(s) in '+concerns.length+' table(s). These are included in the counts.','有 '+concerns.length+' 对表格的 '+concernFields+' 个字段需复核来源，已包含在统计中。'));
  if(pr&&!base)caveats.unshift(t('No comparable base selection. Showing the head only.','基线缺少配对，仅显示当前版本。'));
  if(s.parse_errors)caveats.unshift(t('Parse errors','解析出错')+' × '+s.parse_errors);
  const uncertain=r.tables.filter(row=>row.status==='ambiguous').map(row=>row.headings[0]);
  if(uncertain.length)caveats.unshift(t('More than one source matches ','多个声明可能匹配 ')+uncertain.slice(0,4).join(' · ')+t('. These tables are excluded.','，这些表格未计入匹配。'));
  if(s.linked_tables<s.paired_tables||!s.paired_tables)caveats.unshift(t('Some tables could not be checked.','存在未核对的表格。'));
  if(r.removed?.length)caveats.push(t('A removed hint can reflect lost coverage.','覆盖范围变化也可能导致提示消失。'));
  const warning=caveats.join(' ');
  const cov=coverage(t('Check scope','本次范围'),s,count,warning);side.append(cov);
  if(repo&&sha)cov.append(el('div','revision mono',(base?base.slice(0,10)+' → ':'')+sha.slice(0,10)));
  const detail=el('details','files');
  detail.append(el('summary','',t('Selected files','所选文件')+' · '+(base?current.prior.length+' → ':'')+paths.length));
  for(const [s,list] of [[sha,paths],[base,current.prior||[]]]){
    if(s&&list.length)detail.append(el('b','mono',s.slice(0,12)));
    const byReference=(s===sha?dep:prior)?.files||[];
    for(const p of list){
     const x=el('div');if(byReference.includes(p))x.append(el('span','refTag',t('Referenced','引用')));
     metaLink(x,repo,s,p,1);detail.append(x)
    }
  }
  const labels={matched:t('Linked','已关联'),ambiguous:t('Ambiguous','有歧义'),unresolved:t('Unresolved','未关联')};
  for(const row of r.tables.slice(0,40))detail.append(el('p','note',[...new Set(row.headings)].join(' / ')+' · '+(labels[row.status]||row.status)+' · '+row.fields));
  cov.append(detail);
  const owners={group:t('The group matched a single control.','控件组匹配到单个控件。'),
    parent:t('The subcomponent matched its parent.','子组件匹配到父组件。'),
    shared:t('Several subcomponents share this declaration.','多个子组件匹配到同一个声明。'),
    return:t('A return table matched an input declaration.','返回值表匹配到输入参数声明。')};
  const sourceNotes=concerns.map(row=>row.headings[0]+' · '+owners[row.review]+' '+row.declaration.file+'#L'+row.declaration.line);
  const fileNote=(tag,items,refs)=>items.map(p=>tag+(refs?.files?.includes(p)?t('Referenced · ','引用 · '):'')+p);
  const checks=t('Linked table pairs ','表格对关联 ')+s.linked_tables+' / '+s.paired_tables+t(' · matched fields ',' · 匹配字段 ')+s.matched_fields+
      t(' · type checks ',' · 类型核对 ')+s.type_checks+t(' · default checks ',' · 默认值核对 ')+s.default_checks;
  md={title,scope,engine:'PropParity v'+r.engine,revision:[base,sha].filter(Boolean).join(' → ')||'—',summary:count,rows:[],notes:[checks,warning,...sourceNotes,
   ...fileNote(base?t('Head · ','当前 · '):'',paths,dep),...fileNote(t('Base · ','基线 · '),current.prior||[],prior)]};
  if(concerns.length){
    const c=el('div','card checkSource');
    c.append(el('h3','',t('Review the source match','请先核对匹配来源')),
      el('p','desc',t('A shared name can point to a different component. These notes do not count as findings.','相同字段名可能指向其他组件。下面的来源提醒不计入检查提示。')));
    for(const row of concerns.slice(0,20)){
     const d=row.declaration,p=el('p','sourceLine');
     p.append(el('b','',row.headings[0]+' → '+d.name),el('span','',owners[row.review]));
     metaLink(p,repo,sha,d.file,d.line);c.append(p);
    }
    main.append(c);
  }
  function renderOne(issue,revision,phase){
   const {item:x,loc}=issue,name=t(...(kinds[x.kind]||[x.kind,x.kind]));
   const c=card(x.field,(phase?phase+' · ':'')+name,false);
   const reference=fmt(x.expected??x.field),observed=x.kind==='possible-omission'?t('Not listed in this table','此表未列出'):fmt(x.observed);
   for(const [k,v,pair] of [[t('Source','源码'),reference,x.source],...loc.map(v=>[t('Document','文档'),observed,v])]){
    const line=el('div','reading');line.append(el('b','',k),el('code','',v));metaLink(line,repo,revision,pair[0],pair[1]);c.append(line);
   }
   md.rows.push({field:x.field,kind:(phase?phase+' / ':'')+name,reference,observed,location:loc.map(l=>l.join(':')).join(', '),link:PPRepo.link(repo,revision,x.source[0],x.source[1]),documentLink:PPRepo.link(repo,revision,loc[0][0],loc[0][1])});
   return c;
  }
  const active=r.added||r.issues;
  if(!active.length&&(!concerns.length||s.parse_errors||!s.matched_fields)){
   const noCoverage=!s.linked_tables||!s.matched_fields;
   const caption=noCoverage?t('No field matches to review','未匹配到可核对的字段'):s.parse_errors?t('Review interrupted by a parse error','解析错误，仍需复核'):r.added?t('No new findings in this selection','本次所选范围没有新增提示'):t('No findings in the matched fields','已匹配字段中没有提示');
   const c=el('div','card empty');c.append(el('h3','',caption),el('p','desc',warning));main.append(c);
  }
  for(const row of active.slice(0,100))main.append(renderOne(row,sha,r.added?t('New','新增'):''));
  if(r.added){
   const seen=new Set(r.added.map(x=>JSON.stringify(x)));
   for(const [items,status,rev]of [[r.removed,t('No longer reported','不再报告'),base],[r.issues.filter(x=>!seen.has(JSON.stringify(x))),t('Existing','既有'),sha]]){
     if(!items.length)continue;
     const det=el('details','extra');det.append(el('summary','',status+' · '+items.length));
     for(const row of items.slice(0,100))det.append(renderOne(row,rev,status));main.append(det);
   }
  }
  if(r.issues.length>100||r.removed?.length>100)main.append(el('p','note',t('Large report. Download JSON for the full selection.','提示较多，完整记录请下载 JSON。')));
  if(s.matched_fields){
   const panel=el('details','extra evidence');panel.append(el('summary','',t('Matched fields and source lines','匹配字段及源码位置')+' · '+s.matched_fields));
   let shown=0;
   for(const row of r.tables){
    if(!row.fields||shown>=160)continue;
    const group=el('div','evidenceGroup');
    group.append(el('b','',row.headings[0]+' · '+row.declaration.name));
    for(const [field,where]of Object.entries(row.evidence)){
     if(shown>=160)break;
     const x=el('div','evidenceRow');x.append(el('code','',field));
     metaLink(x,repo,sha,where[0],where[1]);group.append(x);shown++;
    }
    panel.append(group);
   }
   if(shown<s.matched_fields)panel.append(el('p','note',t('See JSON for all matches.','全部匹配见 JSON。')));
   main.append(panel);
  }
 }
 function render(){
  if(location.hash==='#rsuite-5125'&&current.kind!=='saved'&&current.kind!=='pinned')history.replaceState(null,'',location.pathname+location.search);
  const box=$('report'),layout=el('div','layout'),main=el('div','maincol'),side=el('div','side');
  box.replaceChildren();
  if(['saved','pinned'].includes(current.kind))saved(box,layout,main,side);
  else if(current.kind==='fast')shortcut(box,main,side);else full(box,main,side);
  layout.append(main,side);box.append(layout);
 }
 $('lang').onclick=()=>{zh=!zh;document.documentElement.lang=zh?'zh-CN':'en';initLang();editorLang();options();prompt();render();$('error').hidden=true};
 $('guide').onclick=$('privacy').onclick=()=>$('about').showModal();$('close').onclick=()=>$('about').close();
 $('byUrl').onclick=()=>setMode(false);$('byText').onclick=()=>setMode(true);
 $('reset').onclick=()=>loadDraft();$('clear').onclick=()=>loadDraft(true);
 $('catalog').onclick=()=>start(catalog);
 $('stop').onclick=cancel;$('url').oninput=dirty;$('name').oninput=dirty;$('type').onchange=dirty;$('component').onchange=()=>{cancel();$('error').hidden=true;if(current.kind!=='saved')markStale()};
 $('githubForm').onsubmit=e=>{e.preventDefault();start(plan&&!$('picker').hidden?selectChoice:find)};
 $('textForm').onsubmit=e=>{e.preventDefault();start(s=>local(s,false))};
 $('quick').onclick=()=>start(s=>local(s,true));$('runGroup').onclick=()=>start(selectChoice);
 document.addEventListener('click',e=>{for(const d of q('.downloads[open]'))if(!d.contains(e.target))d.open=false});
 document.addEventListener('keydown',e=>{if(e.key==='Escape')for(const d of q('.downloads[open]'))d.open=false});
 initLang();editorLang();current={kind:'saved',after:false};prompt();render();
 function anchor(){
  if(location.hash!=='#rsuite-5125')return;
  cancel();current={kind:'saved',after:false};setMode(false);dirty();markStale(false);
  $('url').value='github.com/rsuite/rsuite/pull/5125';prompt();initLang();render();
  requestAnimationFrame(()=>$('rsuite-5125').scrollIntoView({block:'start'}));
 }
 // Print all finding groups, then restore the reader's expanded state.
 let printOpened=[];
 window.addEventListener('beforeprint',()=>{
  for(const item of q('#report details.extra:not(.evidence)'))if(!item.open){printOpened.push(item);item.open=true}
 });
 window.addEventListener('afterprint',()=>{for(const item of printOpened)item.open=false;printOpened=[]});
 window.addEventListener('hashchange',anchor);anchor();
})();
