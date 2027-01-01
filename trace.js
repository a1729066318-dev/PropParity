'use strict';
// The released parser supplies these records. A relative module is interesting
// only if a declaration refers to the imported binding, e.g. via Pick or extends.
globalThis.PPTrace=(()=>{
 const validName=s=>typeof s==='string'&&/^[a-zA-Z_$][a-zA-Z0-9_$]{0,127}$/.test(s);
 function requests(asts){
   const list=[];
   let skipped=0;
   for(const a of asts){
     if(!a?.path||a.errors?.length)continue;
     const wanted=new Set();
     for(const block of a.blocks||[])for(const ref of block.refs||[]){
       if(validName(ref.name))wanted.add(ref.name);
     }
     const imports=new Map();
     for(const [alias,spec,symbol] of a.imports||[]){
       if(!wanted.has(alias))continue;
       if(imports.has(alias))imports.set(alias,null);
       else imports.set(alias,{spec,symbol});
     }
     const seen=new Map();
     for(const value of imports.values()){
       if(!value){skipped++;continue}
       const {spec,symbol}=value;
       if(typeof spec!=='string'||!/^\.{1,2}\//.test(spec))continue;
       if(!validName(symbol)||spec.length>360||symbol==='default'){skipped++;continue}
       if(!seen.has(spec)){
         if(list.length>=64){skipped++;continue}
         const edge={from:a.path,spec,symbols:[]};
         seen.set(spec,edge);
         list.push(edge);
       }
       const edge=seen.get(spec);
       if(!edge.symbols.includes(symbol)&&edge.symbols.length<32)edge.symbols.push(symbol);
     }
   }
   return {list,skipped};
 }
 // Follow at most one explicit named re-export. Never chase a star export,
 // dynamic import, package name, path alias or a neighbouring component.
 function forwards(ts,files,prior){
   const targets=new Map(),list=[];
   let skipped=0;
   for(const {from,spec,symbols}of prior.list){
     const parts=from.split('/').slice(0,-1);
     let bad=false;
     for(const v of spec.split('/')){
       if(v==='.')continue;
       if(v==='..'){if(!parts.length){bad=true;break}parts.pop()}
       else if(!v||v.startsWith('.')){bad=true;break}
       else parts.push(v);
     }
     if(bad)continue;
     const key=parts.join('/').replace(/(?:^|\/)index(?:\.[tj]sx?)?$/,'');
     if(!targets.has(key))targets.set(key,new Set());
     for(const s of symbols)targets.get(key).add(s);
   }
   for(const {path,body}of files){
     if(!/(?:^|\/)index\.[tj]sx?$/.test(path))continue;
     const wanted=targets.get(path.split('/').slice(0,-1).join('/'));
     if(!wanted?.size)continue;
     const module=ts.createSourceFile(path,body,ts.ScriptTarget.Latest,false);
     if(module.parseDiagnostics.length){skipped++;continue}
     const found=new Map();
     for(const node of module.statements){
       if(!ts.isExportDeclaration(node)||!node.exportClause||!ts.isNamedExports(node.exportClause))continue;
       for(const e of node.exportClause.elements){
         const name=e.name.text;
         if(!wanted.has(name))continue;
         const spec=node.moduleSpecifier&&ts.isStringLiteral(node.moduleSpecifier)?node.moduleSpecifier.text:null;
         const local=e.propertyName?.text||name;
         if(found.has(name)||!spec||!spec.startsWith('./')||spec.length>360||!validName(local)||local==='default')found.set(name,null);
         else found.set(name,{from:path,spec,symbols:[local]});
       }
     }
     for(const name of wanted){
       const edge=found.get(name);
       if(!edge||list.length>=64){skipped++;continue}
       list.push(edge);
     }
   }
   return {list,skipped};
 }
 return {requests,forwards};
})();
