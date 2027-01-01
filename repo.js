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
 async function get(url,signal,json=true,limit=8*1024*1024,blob=null){
   const timer=new AbortController(), abort=()=>timer.abort();
   if(signal.aborted)msg('cancel');
   signal.addEventListener('abort',abort,{once:true});
   const t=setTimeout(abort,25000);
   try{
     const r=await fetch(url,{credentials:'omit',redirect:'error',referrerPolicy:'no-referrer',signal:timer.signal});
     if([403,429].includes(r.status)){
       const issue=new Error('rate'),now=Date.now();
       const reset=r.headers.get('x-ratelimit-remaining')==='0'?Number(r.headers.get('x-ratelimit-reset'))*1000:0;
       const delay=Number(r.headers.get('retry-after'));
       const when=Math.max(reset,delay>0?now+delay*1000:0);
       if(Number.isSafeInteger(when)&&when>now&&when<=now+86400000)issue.until=when;
       throw issue;
     }
     if(r.status===404)msg('missing');
     if(!r.ok)msg('network');
     if(Number(r.headers.get('content-length'))>limit)msg('size');
     const reader=r.body.getReader(); const utf=new TextDecoder('utf-8',{fatal:true});
     let text='',size=0;
     const chunks=[];
     while(true){const {value,done}=await reader.read(); if(done)break;
       if((size+=value.byteLength)>limit){await reader.cancel();msg('size')}
       if(blob)chunks.push(value);
       text+=utf.decode(value,{stream:true});
     }
     text+=utf.decode();if(text.includes('\0'))msg('binary');
     if(blob){
       if(size!==blob.size)msg('mismatch');
       const prefix=new TextEncoder().encode('blob '+size+'\0');
       const bytes=new Uint8Array(prefix.length+size);bytes.set(prefix);
       let offset=prefix.length;
       for(const chunk of chunks){bytes.set(chunk,offset);offset+=chunk.length}
       const actual=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-1',bytes)),v=>v.toString(16).padStart(2,'0')).join('');
       if(actual!==blob.sha)msg('mismatch');
     }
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
 const auxiliary=new Set('prop props type types typing typings interface interfaces'.split(' '));
 const containers=new Set('src components component lib es ui widgets controls elements shared runtime'.split(' '));
 const roots=new WeakMap(), catalogs=new WeakMap();
 const marker=/^(packages|apps|libs|modules|projects|workspaces)$/i;
 const platform=/^(?:ios|android|web|native|taro|ssr|h5|weapp|miniapp)$/i;
 const ignored=/^(?:test|tests|spec|story|stories|demo|demos|example|examples|mock|mocks|benchmark|bench|config|fixture|fixtures|snapshot|snapshots)$/i;
 const suffix=/[.](ios|android|web|native|taro|ssr|h5|weapp|miniapp)$/i;
 const trimExt=name=>name.replace(/\.[^.]+$/,'');
 const sameArea=(a,b)=>!!a&&!!b&&(a===b||a+'s'===b||a===b+'s'||a.replace(/y$/,'ies')===b);
 function platformOf(dirs,stem){
   const hint=stem.match(suffix)?.[1];
   if(hint)return hint.toLowerCase();
   for(let i=dirs.length-1;i>=0;i--){
     const s=dirs[i].toLowerCase();
     if(platform.test(s)&&!nonSource.has(s))return s;
     if(i&&marker.test(dirs[i-1])&&platform.test(s.split('-').at(-1)))return s.split('-').at(-1);
   }
   return '';
 }
 function excluded(parts){
   const stem=trimExt(parts.at(-1));
   return parts.some(k=>k.startsWith('.')||skip.has(k.toLowerCase())||examples.has(k.toLowerCase())||/^(?:mocks|__fixtures__|fixture|__specs__|__stories__)$/i.test(k))||
     stem.split('.').some(k=>ignored.test(k))||/\.min\.js$/i.test(parts.at(-1));
 }
 function packageRoot(dirs){
   for(let i=dirs.length-2;i>=0;i--)if(marker.test(dirs[i]))
     return nonSource.has(dirs[i+1].toLowerCase())?'':dirs.slice(0,i+2).join('/');
   return '';
 }
 function sourceHints(dirs,name){
   const stem=trimExt(name).replace(suffix,''), key=slug(stem);
   const short=slug(stem.replace(/(?:[._-](?:types?|interfaces?)|(?:propTypes|props|properties|attributes|options|params)(?:type|interface)?)$/i,'').replace(/(?:Types?|Interfaces?)$/,''));
   const base=dirs.slice();
   while(base.length&&auxiliary.has(slug(base.at(-1))))base.pop();
   let i=base.length-1;
   while(i>=0&&(generic.has(slug(base[i]))||auxiliary.has(slug(base[i]))))i--;
   const owner=i<0?'':slug(base[i]), hints=[];
   if(owner){
     const anchor=owner===key||owner===short||key==='index'||auxiliary.has(key);
     const parent=base.slice(0,i), area=slug(parent.at(-1)||'');
     const direct=!i||containers.has(area)||packageRoot(parent)===parent.join('/')||packageRoot(base.slice(0,i+1))===base.slice(0,i+1).join('/');
     hints.push({tag:owner,root:parent.concat(owner).join('/'),anchor,direct,dir:base.slice(0,i+1).join('/'),area:direct?'':area,depth:i,explicit:key!=='index'&&anchor});
   }
   // A file nested under a different component belongs to that component.
   // E.g. src/DateRangePicker/Calendar.tsx must never select Calendar.
   const tail=slug(base.at(-1)||'');
   const flat=!base.length||containers.has(tail)||packageRoot(base)===base.join('/');
   // Unfamiliar subdirectories only qualify when a matching documentation
   // category independently identifies them, e.g. edge/Line and edges/line.ts.
   if(flat||(!generic.has(tail)&&!auxiliary.has(tail)&&tail.endsWith('s'))){
     for(const tag of new Set([key,short])){
       if(tag&&tag!==owner&&!generic.has(tag)&&!auxiliary.has(tag))
         hints.push({tag,root:base.concat(tag).join('/'),anchor:true,direct:flat,area:flat?'':tail,depth:base.length,explicit:true});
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
   const clean=[...dirs,name],target=platformOf(dirs,name);
   const label=[...dirs,name.replace(suffix,'')].reverse().find(p=>slug(p)&&!generic.has(slug(p)));
   const areas=dirs.map(slug).filter(x=>x!==slug(label||'')&&!generic.has(x)&&!nonSource.has(x));
   return {key:clean.join('/').toLowerCase(),label,component:slug(label||''),target,area:areas.at(-1)||'',lang:!lang?'base':/^en/i.test(lang)?'en':'zh'};
 }
 function groups(tree){
   if(tree.truncated||!Array.isArray(tree.tree)||tree.tree.length>60000)msg('tree');
   const docs=new Map(),sources=new Map(),seen=new Set(),entries=new Map();
   for(const item of tree.tree){
     const p=item?.path;
     if(good(p)&&seen.has(p))msg('tree');
     if(good(p))seen.add(p);
     if(!good(p)||item.type!=='blob'||!['100644','100755'].includes(item.mode)||!validSha(item.sha))continue;
     const parts=p.split('/'),name=parts.at(-1);
     if(excluded(parts))continue;
     if(/\.mdx?$/i.test(p)){
       const tag=identity(p);
       if(!tag.component)continue;
       if(!docs.has(tag.key))docs.set(tag.key,{...tag,en:[],zh:[],base:[]});
       docs.get(tag.key)[tag.lang].push(item);
     }else if(/\.(?:tsx?|jsx?|vue)$/i.test(name)&&!p.toLowerCase().endsWith('.d.ts')){
       const dirs=parts.slice(0,-1);
       if(dirs.some(k=>nonSource.has(k.toLowerCase())))continue;
       entries.set(p,item);
       const scope=packageRoot(dirs),target=platformOf(dirs,trimExt(name));
       for(const {tag,root,anchor,direct,dir,area,depth,explicit} of sourceHints(dirs,name)){
         if(!sources.has(tag))sources.set(tag,new Map());
         const buckets=sources.get(tag);
         const id=target+'\0'+root;
         if(!buckets.has(id))buckets.set(id,{scope,root,target,area,depth,items:[],anchor:false});
         const b=buckets.get(id);
         b.items.push(item);b.anchor||=anchor;b.direct||=direct;b.explicit||=explicit;
         if(dir&&b.dir&&dir!==b.dir)b.ambiguous=true;
         if(dir)b.dir=dir;
       }
     }
   }
   const pairs=new Map(),catalog={entries,tree:tree.tree};
   const hasIndex=dir=>['index.ts','index.tsx','index.vue','index.js','index.jsx'].some(s=>entries.has(dir+'/'+s));
   function eligible(b,d){
     if(!b.anchor||b.target!==d.target)return false;
     const parent=b.dir?.split('/').slice(0,-1)||[];
     if(!b.direct&&!sameArea(d.area,b.area)){
       if(!b.dir||b.area!=='layouts'||!hasIndex(parent.join('/'))||!hasIndex(b.dir))return false;
     }
     const i=parent.lastIndexOf('src');
     return !(i>=0&&parent.length>i+2&&parent.at(-1)==='components'&&!b.explicit&&!hasIndex(parent.slice(0,-1).join('/')));
   }
   for(const d of docs.values()){
     const aliases=[d.en,d.zh,d.base].filter(a=>a.length);
     if(aliases.length<2||aliases.some(a=>a.length!==1))continue;
     const scopes=new Set(aliases.map(a=>packageRoot(a[0].path.split('/').slice(0,-1))));
     if(scopes.size!==1)continue;
     const scope=[...scopes][0];
     const pool=sources.get(d.component);
     if(!pool||pool.size>64)continue;
     let candidates=[...pool.values()].filter(b=>eligible(b,d));
     if(scope||candidates.some(b=>!b.scope))candidates=candidates.filter(b=>b.scope===scope);
     else candidates=candidates.filter(b=>!/(^|\/)apps\//i.test(b.scope));
     if(new Set(candidates.map(b=>b.scope)).size!==1)continue;
     if(candidates.some(b=>b.area&&sameArea(d.area,b.area)))candidates=candidates.filter(b=>b.area&&sameArea(d.area,b.area));
     if(candidates.length>1){
       // Only prefer a containing public directory over its own nested namesake.
       candidates=candidates.filter(b=>!candidates.some(a=>a!==b&&a.dir&&b.dir?.startsWith(a.dir+'/')));
     }
     // A package-level src/X entry outranks an internal component named X.
     const publicRoots=candidates.filter(b=>b.dir&&/(?:^|\/)src\/[^/]+$/i.test(b.dir)&&(b.explicit||hasIndex(b.dir)));
     if(publicRoots.length&&candidates.every(b=>publicRoots.includes(b)||/\/components\/[^/]+$/i.test(b.dir||'')))candidates=publicRoots;
     if(candidates.length!==1||candidates[0].ambiguous)continue;
     const {items:src,root}=candidates[0];
     const files=[...aliases.map(a=>a[0]),...src];
     const over=src.length>16||files.some(f=>!Number.isSafeInteger(f.size)||f.size<0||f.size>512*1024)||files.reduce((n,f)=>n+f.size,0)>2097152;
     pairs.set(d.key,{key:d.key,label:d.label,files,over});
     roots.set(pairs.get(d.key),root);
     catalogs.set(pairs.get(d.key),catalog);
   }
   return pairs;
 }
 function expand(group,trace,prior=[]) {
   const catalog=catalogs.get(group),list=trace?.list;
   if(!catalog||group.over||!Array.isArray(list)||list.length>64||!globalThis.PPEdges)msg('engine');
   const selected=globalThis.PPEdges.select(catalog.tree,[...group.files,...prior].map(f=>f.path),list);
   let skipped=selected.skipped+(trace.skipped||0);
   const files=[];
   const primary=group.files.find(f=>catalog.entries.has(f.path));
   if(!primary)msg('tree');
   const boundary=path=>{
     const parts=path.split('/'),file=parts.pop();
     return [packageRoot(parts),platformOf(parts,trimExt(file))].join('\0');
   };
   for(const p of selected.paths){
     const f=catalog.entries.get(p);
     if(!f||boundary(p)!==boundary(primary.path)){skipped++;continue}
     files.push(f);
   }
   return {files,skipped};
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
 async function load(plan,choice,signal,progress,verify=false){
   if(!choice||choice.blocked)msg('size');
   for(const side of [choice.head,choice.base].filter(Boolean)){
     const n=side.files.filter(f=>/\.mdx?$/i.test(f.path)).length;
     if(n>3||side.files.length-n>16||side.files.some(f=>!good(f.path)||!validSha(f.sha)||!Number.isSafeInteger(f.size)||f.size<0||f.size>524288)||side.files.reduce((s,f)=>s+f.size,0)>2097152)msg('size');
   }
   const cache=new Map(),total=new Set([...choice.head.files,...(choice.base?.files||[])].map(f=>f.sha)).size;
   let done=0;
   async function text(f,sha){
     if(!cache.has(f.sha))cache.set(f.sha,(async()=>{
       if(!validSha(sha)||!good(f.path)||parseURL('https://github.com/'+plan.repo).repo!==plan.repo)msg('address');
       const b=await get(raw+plan.repo+'/'+sha+'/'+encode(f.path),signal,false,524288,verify?f:null);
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
 // Optional, bounded discovery after the user selects a component. The
 // analyzer passes symbol references only. The page owns all network reads.
 async function collect(plan,choice,input,inspect,signal,progress) {
   const sides=choice.base?['head','base']:['head'];
   const records={head:[],base:[]},dependencies={},extra={head:[],base:[]};
   const requests=await inspect({discover:'direct',head:input.head,base:input.base});
   const more=async traces=>{
     if(signal.aborted)msg('cancel');
     const additions={};
     for(const side of sides){
       const next=expand(choice[side],traces[side],records[side]);
       records[side].push(...next.files);
       dependencies[side]={files:records[side].map(f=>f.path),skipped:next.skipped+(dependencies[side]?.skipped||0)};
       additions[side]={files:next.files};
     }
     const data=await load(plan,additions,signal,progress,true);
     for(const side of sides)extra[side].push(...data[side]);
   };
   await more(requests);
   if(sides.some(s=>extra[s].some(f=>/(?:^|\/)index\.[tj]sx?$/.test(f.path)))){
     const links=await inspect({discover:'forward',requests,head:extra.head,base:choice.base?extra.base:null});
     await more(links);
   }
   if(signal.aborted)msg('cancel');
   return {head:[...input.head,...extra.head],base:choice.base?[...input.base,...extra.base]:null,dependencies};
 }
 globalThis.PPImports=Object.freeze({expand,collect});
 return {prepare,load,link,parseURL,groups,identity};
})();
