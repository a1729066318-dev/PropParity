'use strict';
// The only executable inputs are bundled engine files. Project text crosses as JSON.
import {parsePropFile} from './runtime/index-browser.js';
import {ts} from './runtime/typescript.js';
import './trace.js';
import {loadPyodide} from './runtime/pyodide.mjs';
async function prepare() {
  const root = new URL('runtime/', self.location.href).href;
  const [py, files] = await Promise.all([
    loadPyodide({indexURL:root, fullStdLib:false}),
    fetch(root+'scanner.json',{credentials:'omit'}).then(r => {
      if (!r.ok) throw Error('missing scanner');
      return r.json();
    })
  ]);
  py.FS.mkdir('/app'); py.FS.mkdir('/app/propparity');
  for (const [name, code] of Object.entries(files)) {
    if(!/^[a-z_]+\.py$/.test(name)) throw Error('bad module');
    py.FS.writeFile('/app/propparity/'+name,code);
  }
  py.runPython(`
import sys, json, re
from collections import defaultdict
sys.path.insert(0,'/app')
from propparity.crosscheck import analyze
from propparity.delta import partition, scope_changes, locations, findings
def compact(rows):
    return [dict(item=x, loc=locations(p,t,x), paths=p['paths'], languages=p['languages'],
               heading=t['headings'], declaration=t['declaration']['name']) for p,t,x in rows]
def make(data):
    return analyze(data['docs'],data['asts'])
def describe(report):
    # Keep the release engine's counts intact. Flag candidate ownership for
    # review separately, never as an issue or a confirmed documentation error.
    norm=lambda text:re.sub('[^a-z0-9]','',text.lower())
    result=[]
    for p in report['pages']:
        siblings=defaultdict(set)
        for t in p['tables']:
            dec=t.get('declaration')
            if not dec: continue
            for h in t['headings']:
                parent,sep,child=h.rpartition('.')
                if sep and norm(parent) and norm(child):
                    siblings[(norm(parent),dec['file'],dec['line'])].add(norm(child))
        for t in p['tables']:
            dec=t.get('declaration')
            reason=None
            if dec:
                owner=re.sub('props$','',norm(dec['name']))
                for heading in t['headings']:
                    label=norm(heading)
                    parent,sep,child=heading.rpartition('.')
                    if not owner or not label or label==owner:continue
                    if label==owner+'group':reason='group'
                    elif label in ('returns','returnvalue','returnvalues') and norm(dec['name']).endswith('props'):reason='return'
                    elif sep and norm(parent)==owner:reason='parent'
                    elif sep and not owner.endswith(norm(child)) and len(siblings[(norm(parent),dec['file'],dec['line'])])>1:
                        reason='shared'
                    if reason:break
            result.append(dict(paths=p['paths'],status=t['status'],headings=t['headings'],docLines=t['doc_lines'],
                         fields=len(t['evidence']),declaration=dec,evidence=t['evidence'],review=reason))
    return result
def compare(raw):
    payload = json.loads(raw)
    head = make(payload['head'])
    out = {'engine':head['version'],'summary':head['summary'],
           'issues':compact(findings(head)),
           'tables':describe(head)}
    if payload.get('base') is not None:
        base=make(payload['base'])
        fresh,existing,dropped=partition(head,base)
        out.update(base=base['summary'], added=compact(fresh),removed=compact(dropped),
                existing=len(existing),changes=scope_changes(head,base,fresh,dropped),baseTables=describe(base))
    return json.dumps(out,ensure_ascii=True)
`);
  return py;
}
function analyzeSubset(files) {
  const docs=Object.create(null), asts=[];
  for(const {path,body} of files) {
    const text=body.replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n');
    if(/\.mdx?$/i.test(path)) docs[path]=text;
    else asts.push(parsePropFile([path,text]));
  }
  return {docs,asts};
}
let runtime;
self.onmessage=async({data})=>{
  try {
    if(data.discover){
      const inspect=side=>data.discover==='direct'
        ?globalThis.PPTrace.requests(analyzeSubset(data[side]).asts)
        :globalThis.PPTrace.forwards(ts,data[side],data.requests[side]);
      self.postMessage({requests:{head:inspect('head'),base:data.base?inspect('base'):null}});
      return;
    }
    runtime ||= prepare();
    const py=await runtime;
    self.postMessage({stage:'parsing'});
    const input=JSON.stringify({head:analyzeSubset(data.head),base:data.base?analyzeSubset(data.base):null});
    if(input.length>16*1024*1024) throw Error('too complex');
    py.globals.set('scan_data',input);
    try { self.postMessage({result:JSON.parse(py.runPython('compare(scan_data)'))}); }
    finally {py.globals.delete('scan_data');}
  } catch(error) {self.postMessage({failed:true,reason:String(error?.name||'Error')});}
};
