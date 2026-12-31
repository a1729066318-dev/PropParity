'use strict';
// Public GitHub only. Never pass through credentials or load repository scripts.
globalThis.PPRepo=(()=>{
 const api='https://api.github.com/repos/',raw='https://raw.githubusercontent.com/';
 const validSha=s=>typeof s==='string'&&/^[a-f0-9]{40}$/.test(s);
 const msg=k=>{throw new Error(k)};
 function parseURL(text){
   const match=/^(?:https:\/\/)?github\.com\/([a-z\d][a-z\d-]{0,38})\/([a-z\d_.-]{1,100})(?:\/pull\/([1-9]\d{0,8})(?:\/(?:files|commits))?)?\/?$/i.exec(text.trim());
   if(!match||/^(?:\.{1,2}|.*\.git)$/i.test(match[2]))msg('address');
   return {repo:match[1]+'/'+match[2],pr:match[3]||''};
 }
 const good=p=>typeof p==='string'&&p.length>0&&p.length<=360&&!/[\u0000-\u001f\u007f\\\u202a-\u202e\u2066-\u2069\ud800-\udfff]/u.test(p)&&p.split('/').every(k=>k&&k!=='.'&&k!=='..');
 const encode=p=>p.split('/').map(encodeURIComponent).join('/');
 function link(repo,sha,path,line){
   if(!repo||!validSha(sha)||!good(path)||!Number.isSafeInteger(line)||line<1)return '';
   try{if(parseURL('https://github.com/'+repo).repo!==repo)return ''}catch{return ''}
   return 'https://github.com/'+repo+'/blob/'+sha+'/'+encode(path)+'#L'+line;
 }
 async function get(url,signal,json=true,limit=8*1024*1024){
   const timer=new AbortController(), abort=()=>timer.abort();
   if(signal.aborted)msg('cancel');
   signal.addEventListener('abort',abort,{once:true});
   const t=setTimeout(abort,25000);
   try{
     const r=await fetch(url,{credentials:'omit',redirect:'error',referrerPolicy:'no-referrer',signal:timer.signal});
     if([403,429].includes(r.status))msg('rate');
     if(r.status===404)msg('missing');
     if(!r.ok)msg('network');
     if(Number(r.headers.get('content-length'))>limit)msg('size');
     const reader=r.body.getReader(); const utf=new TextDecoder('utf-8',{fatal:true});
     let text='',size=0;
     while(true){const {value,done}=await reader.read(); if(done)break;
       if((size+=value.byteLength)>limit){await reader.cancel();msg('size')}
       text+=utf.decode(value,{stream:true});
     }
     text+=utf.decode();if(text.includes('\0'))msg('binary');
     return json?JSON.parse(text):text;
   }finally{timer.abort();clearTimeout(t);signal.removeEventListener('abort',abort);}
 }
 const slug=s=>s.toLowerCase().replace(/[^a-z0-9]/g,'');
 const lang='en(?:[-_]?(?:us|gb))?|zh(?:[-_]?(?:cn|hans))?|cn';
 const locale=new RegExp('^(?:'+lang+')$','i'),post=new RegExp('(?:^|[._-])('+lang+')$','i'),pre=new RegExp('^('+lang+')[._-]','i');
 const skip=new Set('node_modules vendor dist build coverage generated __tests__ test tests __snapshots__ snapshots __demo__ __mocks__ fixtures benchmark storybook-static playground'.split(' '));
 const generic=new Set('doc docs documentation components component packages web api examples example demo demos guide src main index readme demoentry indexdemoentry indexdemo props properties attributes usage overview basic intro reference common pages md markdown en cn zh enus zhcn'.split(' '));
 // Keep Markdown and implementation discovery separate. Documentation-site
 // routes, stories and examples are not component declarations.
 const examples=new Set('demo demos example examples sample samples story stories storybook __stories__ __demos__ __examples__ e2e bench benchmarks __benchmarks__'.split(' '));
 const nonSource=new Set('doc docs documentation website site docsite'.split(' '));
 const auxiliary=new Set('prop props type types interface interfaces'.split(' '));
 const containers=new Set('src components component lib es ui widgets controls elements shared'.split(' '));
 const roots=new WeakMap();
 function packageRoot(dirs){
   const at=dirs.findIndex(d=>/^(packages|apps|libs|modules|projects|workspaces)$/i.test(d));
   return at<0||at+1>=dirs.length||nonSource.has(dirs[at+1].toLowerCase())?'':dirs.slice(0,at+2).join('/');
 }
 function sourceHints(dirs,name){
   const stem=name.replace(/\.[^.]+$/,''), key=slug(stem);
   const short=slug(stem.replace(/(?:[._-](?:types?|interfaces?)|(?:propTypes|props|properties|attributes|options|params)(?:type|interface)?)$/i,'').replace(/(?:Types?|Interfaces?)$/,''));
   const base=dirs.slice();
   while(base.length&&auxiliary.has(slug(base.at(-1))))base.pop();
   let i=base.length-1;
   while(i>=0&&(generic.has(slug(base[i]))||auxiliary.has(slug(base[i]))))i--;
   const owner=i<0?'':slug(base[i]), hints=[];
   if(owner){
     const anchor=owner===key||owner===short||key==='index'||auxiliary.has(key);
     const direct=anchor&&key!=='index'&&(!i||containers.has(slug(base[i-1])));
     hints.push({tag:owner,root:base.slice(0,i).concat(owner).join('/'),anchor,direct,dir:base.slice(0,i+1).join('/')});
   }
   // A file nested under a different component belongs to that component.
   // E.g. src/DateRangePicker/Calendar.tsx must never select Calendar.
   if(!base.length||containers.has(slug(base.at(-1)))||packageRoot(base)===base.join('/')){
     for(const tag of new Set([key,short])){
       if(tag&&tag!==owner&&!generic.has(tag)&&!auxiliary.has(tag))
         hints.push({tag,root:base.concat(tag).join('/'),anchor:true,direct:true});
     }
   }
   return hints;
 }
 function identity(path){
   const parts=path.split('/'),file=parts.pop();let lang='',name=file.replace(/\.mdx?$/i,'');
   const dirs=parts.filter(p=>{if(!locale.test(p))return true;lang=p;return false});
   const m=name.match(post)||name.match(pre);
   if(m){lang=m[1];name=name.replace(m[0],'')}
   if(!name||/^readme$/i.test(name))name='index';
   const clean=[...dirs,name],label=clean.slice().reverse().find(p=>slug(p)&&!generic.has(slug(p)));
   return {key:clean.join('/').toLowerCase(),label,component:slug(label||''),lang:!lang?'base':/^en/i.test(lang)?'en':'zh'};
 }
 function groups(tree){
   if(tree.truncated||!Array.isArray(tree.tree)||tree.tree.length>60000)msg('tree');
   const docs=new Map(),sources=new Map();
   for(const item of tree.tree){
     const p=item.path;
     if(!good(p)||item.type!=='blob'||!['100644','100755'].includes(item.mode)||!validSha(item.sha))continue;
     const parts=p.split('/'),name=parts.at(-1);
     if(parts.some(k=>k.startsWith('.')||skip.has(k.toLowerCase())||examples.has(k.toLowerCase()))||/\.(?:test|spec|stories|story|demo|example|mock|bench)\.|\.min\.js$/i.test(name))continue;
     if(/\.mdx?$/i.test(p)){
       const tag=identity(p);
       if(!tag.component)continue;
       if(!docs.has(tag.key))docs.set(tag.key,{...tag,en:[],zh:[],base:[]});
       docs.get(tag.key)[tag.lang].push(item);
     }else if(/\.(?:tsx?|jsx?|vue)$/i.test(name)&&!p.endsWith('.d.ts')){
       const dirs=parts.slice(0,-1);
       if(dirs.some(k=>nonSource.has(k.toLowerCase())))continue;
       const scope=packageRoot(dirs);
       for(const {tag,root,anchor,direct,dir} of sourceHints(dirs,name)){
         if(!sources.has(tag))sources.set(tag,new Map());
         const buckets=sources.get(tag);
         if(!buckets.has(root))buckets.set(root,{scope,root,items:[],anchor:false});
         const b=buckets.get(root);
         b.items.push(item);b.anchor||=anchor;b.direct||=direct;
         if(dir&&b.dir&&dir!==b.dir)b.ambiguous=true;
         if(dir)b.dir=dir;
       }
     }
   }
   const pairs=new Map();
   for(const d of docs.values()){
     const aliases=[d.en,d.zh,d.base].filter(a=>a.length);
     if(aliases.length<2||aliases.some(a=>a.length!==1))continue;
     const scopes=new Set(aliases.map(a=>packageRoot(a[0].path.split('/').slice(0,-1))));
     if(scopes.size!==1)continue;
     const scope=[...scopes][0];
     let candidates=[...(sources.get(d.component)?.values()||[])].filter(b=>b.anchor);
     if(scope||candidates.some(b=>!b.scope))candidates=candidates.filter(b=>b.scope===scope);
     else candidates=candidates.filter(b=>!/(^|\/)apps\//i.test(b.scope));
     if(new Set(candidates.map(b=>b.scope)).size!==1)continue;
     if(candidates.some(b=>b.direct))candidates=candidates.filter(b=>b.direct);
     if(candidates.length!==1||candidates[0].ambiguous)continue;
     const {items:src,root}=candidates[0];
     const files=[...aliases.map(a=>a[0]),...src];
     const over=src.length>16||files.some(f=>!Number.isSafeInteger(f.size)||f.size<0||f.size>512*1024)||files.reduce((n,f)=>n+f.size,0)>2097152;
     pairs.set(d.key,{key:d.key,label:d.label,files,over});
     roots.set(pairs.get(d.key),root);
   }
   return pairs;
 }
 async function prepare(input,signal){
   const {repo,pr}=parseURL(input),url=api+repo;
   const json=route=>get(url+route,signal);
   let head,base,changes;
   if(pr){
     const pull=await json('/pulls/'+pr);
     if(!validSha(pull.base?.sha)||!validSha(pull.head?.sha))msg('missing');
     head=pull.head.sha;
     const diff=await json('/compare/'+pull.base.sha+'...'+head+'?per_page=1');
     base=diff.merge_base_commit?.sha;
     if(!validSha(base)||!Array.isArray(diff.files)||diff.files.length!==pull.changed_files)msg('partial');
     changes=new Set(diff.files.flatMap(f=>[f.filename,f.previous_filename]).filter(good));
   }else{
     const latest=await json('/commits?per_page=1');head=latest[0]?.sha;
   }
   if(!validSha(head))msg('missing');
   const tree=async sha=>{const d=await json('/git/trees/'+sha+'?recursive=1');return groups(d)};
   const [now,old]=await Promise.all([tree(head),base?tree(base):null]);
   const choices=[];
   for(const a of now.values()){
     const previous=old?.get(a.key);
     const b=previous&&roots.get(a)===roots.get(previous)?previous:undefined;
     if(changes&&![...a.files,...(b?.files||[])].some(f=>changes.has(f.path))) continue;
     choices.push({key:a.key,label:a.label,head:a,base:b,blocked:a.over||!!b?.over});
   }
   choices.sort((a,b)=>Number(a.blocked)-Number(b.blocked)||a.label.localeCompare(b.label)||a.key.localeCompare(b.key));
   if(!choices.length)msg(pr?'unpairedPR':'unpaired');
   if(choices.every(c=>c.blocked))msg('size');
   return {repo,pr,head,base,choices};
 }
 async function load(plan,choice,signal,progress){
   if(!choice||choice.blocked)msg('size');
   const cache=new Map(),total=new Set([...choice.head.files,...(choice.base?.files||[])].map(f=>f.sha)).size;
   let done=0;
   async function text(f,sha){
     if(!cache.has(f.sha))cache.set(f.sha,(async()=>{
       if(!validSha(sha)||!good(f.path)||parseURL('https://github.com/'+plan.repo).repo!==plan.repo)msg('address');
       const b=await get(raw+plan.repo+'/'+sha+'/'+encode(f.path),signal,false,524288);
       progress(++done,total);return b;
     })());
     return {path:f.path,body:await cache.get(f.sha)};
   }
   async function files(group,sha){
     let result=[];
     for(let i=0;i<group.files.length;i+=4)result.push(...await Promise.all(group.files.slice(i,i+4).map(f=>text(f,sha))));
     return result;
   }
   return {head:await files(choice.head,plan.head),base:choice.base?await files(choice.base,plan.base):null};
 }
 return {prepare,load,link,parseURL,groups,identity};
})();
