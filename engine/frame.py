"""Create a portable document for the same sandbox used by QA and the web client."""

import json, os, secrets, shutil, subprocess
from .data import ROOT, STATE
from functools import lru_cache


@lru_cache
def vendor(name):
    return (STATE / "lib" / (name + ".js")).read_text("utf8").replace("</script", "<\\/script")


def js(x):
    return json.dumps(x, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")


@lru_cache(maxsize=128)
def validate(code):
    """Fail closed on syntax, policy, timeout or unavailable parser."""
    if not isinstance(code, str) or len(code) > 40000:
        raise ValueError("Expected at most 40000 JavaScript characters")
    env = {k: v for k, v in os.environ.items()
           if k.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP"}}
    try:
        check = subprocess.run(
            [shutil.which("node") or "node", "scripts/js-policy.mjs", "--check"],
            input=code.encode(), capture_output=True, timeout=10, cwd=ROOT, env=env,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ValueError("Renderer parser unavailable") from e
    if check.returncode or check.stdout != b"OK":
        raise ValueError(check.stdout.decode(errors="replace")[:180] or "Renderer rejected")


# Only preflight instruments the supplied library functions. Never wrap or
# modify the shared vendor bundles, and never change user-visible row order.
PROBE = """
function observe(lib, namespace, names, seen){
 const proxy=Object.create(lib);
 for(const name of names){
  const [ns,k]=name.split('.');
  if(ns!==namespace||!Object.hasOwn(lib,k)||typeof lib[k]!=='function')continue;
  Object.defineProperty(proxy,k,{value:new Proxy(lib[k],{
   apply(fn,receiver,args){seen.add(name);return Reflect.apply(fn,receiver,args)}
  })});
 }
 return proxy;
}
function watchTree(tree,groups,leaves){
 for(const group of tree?.children||[]){
  const key=group.key;
  Object.defineProperty(group,'key',{get(){groups.add(key);return key}});
  for(const leaf of group.children){
   const i=leaf.index;
   Object.defineProperty(leaf,'index',{get(){leaves.add(i);return i}});
  }
 }
}
"""


def frame(v, token="", *, probe=False):
    code = v["code"]
    validate(code)
    nonce = secrets.token_urlsafe(16)
    return (
        """<!doctype html><html><head><meta charset=utf-8><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'nonce-"""
        + nonce
        + """'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'; worker-src 'none'">
<title>ScholarLens · Interactive figure</title><style>
*{box-sizing:border-box}body{font:14px 'Segoe UI',Arial,sans-serif;margin:0;color:#142f47;background:white}
#chart{position:relative;width:100vw;height:100vh;overflow:auto}svg{display:block}text{font-family:inherit;paint-order:stroke fill;stroke:white;stroke-width:3px;stroke-linejoin:round}
[data-mark]{cursor:pointer}[data-mark]:focus:not(:focus-visible){outline:none}[data-mark]:focus-visible{outline:2px dashed #027667;outline-offset:2px} [data-mark].sl-selected{filter:drop-shadow(0px 0px 3px #0b998f);stroke:#102d45!important;stroke-width:3.4px!important;opacity:1!important;stroke-opacity:1!important}
[data-mark].sl-selected circle{stroke:#006e65!important;stroke-width:3px!important;fill:#77e1d0!important}text[font-size="10px"],text[font-size="11px"]{font-size:12px}#tip{overflow-wrap:anywhere;position:fixed;max-width:min(300px,88vw);background:#102e43;color:white;pointer-events:none;padding:10px 13px;line-height:1.5;border-radius:7px;z-index:9999;white-space:pre-line;box-shadow:0 5px 28px #11293830;font-size:13px}
button,select,input{accent-color:#078273;font:inherit}
</style></head><body><div id="chart"></div><div id="tip" hidden></div>
<script nonce='"""
        + nonce
        + "'>"
        + vendor("d3")
        + "\n"
        + vendor("plot")
        + """</script><script nonce='"""
        + nonce
        + """'>
(()=>{
const token="""
        + js(token)
        + """,source="""
        + js(v["tables"])
        + ",tree="
        + js(v.get("hierarchy"))
        + ",required="
        + js(v["design"]["primitives"] if probe else None)
        + ";"
        + (PROBE if probe else "")
        + """
const send=(kind,payload)=>{if(window!==parent)parent.postMessage({token,kind,payload},'*')};
window.onerror=(m)=>{send('error',String(m).slice(0,220));};
const chart=document.getElementById('chart'),tip=document.getElementById('tip');
let chosen={},rows=new WeakMap(),cleanup,version=0;
const names=new Map();
for(const table of Object.values(source))for(const row of table){
 const name=Object.entries(row).find(([k])=>/(^|_)name$/i.test(k))?.[1];
 if(name)for(const x of Object.values(row))if(typeof x==='string'&&/^[A-Z][0-9]{6,}$/.test(x))names.set(x,name);
}
function paint(){
 chart.querySelectorAll('[data-mark]').forEach(e=>{const [key,i]=rows.get(e)||[];e.classList.toggle('sl-selected',chosen[key]?.includes(i)===true)});
}
function pick(key,indices){
 if(!source[key]||!Array.isArray(indices)||indices.some(i=>!Number.isInteger(i)||!source[key][i]))return;
 chosen=indices.length?{[key]:[...new Set(indices)]}:{};paint();send('selection',chosen)
}
function mark(el,key,i,label){
 if(i==null){el.style.pointerEvents='none';return} if(!Number.isInteger(i)||!source[key]?.[i])throw Error('Invalid mark index '+key+' '+i);
 if(chosen[key]?.includes(i))el.classList.add('sl-selected');
 const idNames=Object.values(source[key][i]).filter(x=>names.has(x)).map(x=>names.get(x));
 if(idNames.length>1&&!String(label).includes(idNames[0]))label=idNames.join(' · ')+'\\n'+label;
 label=String(label).replace(/\\[?["']?W[0-9]{6,}[^\\n]{24,}/g,token?'See linked papers in Evidence':'See the embedded data');
 el.setAttribute('data-mark',key+':'+i);rows.set(el,[key,i]);el.setAttribute('tabindex','0');el.setAttribute('aria-label',String(label));el.setAttribute('role','button');
 const show=(e)=>{tip.hidden=false;tip.textContent=label;let r=el.getBoundingClientRect();tip.style.left=Math.max(5,Math.min(innerWidth-tip.offsetWidth-6,(e.clientX||r.x)+12))+'px';tip.style.top=Math.max(5,Math.min(innerHeight-tip.offsetHeight-5,(e.clientY||r.y)+14))+'px'};
 const hide=()=>tip.hidden=true;
 const toggle=e=>{if(e.defaultPrevented)return;e.stopImmediatePropagation();let s=chosen[key]||[];pick(key,s.includes(i)?s.filter(x=>x!==i):e.shiftKey?[...s,i]:[i])};
 el.addEventListener('pointermove',show);el.addEventListener('pointerenter',show);el.addEventListener('focus',show);
 el.addEventListener('blur',hide);el.addEventListener('pointerleave',hide);el.addEventListener('click',toggle,true);
 el.addEventListener('keydown',e=>{if(['Enter',' '].includes(e.key))toggle(e)});
}
let stopFit=()=>{};
function fitContent(){
 stopFit();
 const svg=chart.querySelector(':scope > svg:only-of-type');
 if(!svg||svg.hasAttribute('viewBox'))return;
 let active=true;
 const stop=()=>{active=false;for(let e of ['wheel','pointerdown','keydown'])chart.removeEventListener(e,stop,true)};
 stopFit=stop;
 for(let e of ['wheel','pointerdown','keydown'])chart.addEventListener(e,stop,true);
 function fit(){
  if(!active||!svg.isConnected)return;
  const b=svg.getBBox(),w=svg.clientWidth,h=svg.clientHeight;
  if(!b.width||!b.height||!w||!h)return;
  if(b.x<0||b.y<0||b.x+b.width>w||b.y+b.height>h||svg.hasAttribute('viewBox')){
   svg.setAttribute('viewBox',[b.x-16,b.y-16,b.width+32,b.height+32].join(' '));
  }
 }
 fit();
 for(const ms of [90,240,500,900,1500,2500,4200,6000])setTimeout(fit,ms)
}
function draw(){
 if(cleanup instanceof Function)cleanup();rows=new WeakMap();chart.replaceChildren();tip.hidden=true;
 const tables=structuredClone(source);const width=innerWidth,height=innerHeight;
 const hierarchy=structuredClone(tree);
 const params={container:chart,tables,width,height,d3,Plot,mark,pick,hierarchy};
 const calls=new Set(),groups=new Set(),leaves=new Set();
 if(required){
  params.d3=observe(d3,'d3',required,calls);
  params.Plot=observe(Plot,'Plot',required,calls);
  watchTree(hierarchy,groups,leaves);
 }
 cleanup=render(params);paint();fitContent();
 send('ready',required?{calls:[...calls],groups:groups.size,leaves:leaves.size}:{});
}
addEventListener('message',e=>{if(e.source!==parent||e.data?.token!==token)return;
 if(e.data.kind==='reset'){chosen={};draw()}else if(e.data.kind==='highlight'){chosen=e.data.payload||{};paint()}});
addEventListener('resize',()=>{clearTimeout(version);version=setTimeout(draw,120)});
draw();
function wrapper(){
"use strict";
"""
        + code
        + """
return render;
}
function render(params){return wrapper()(params)}
})();
</script></body></html>"""
    )


def offline(v):
    from html import escape

    title = escape(v["title"])
    body = escape(frame(v))
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><style>body{{margin:0;font:16px Segoe UI,Arial;color:#133149}}header{{padding:15px 24px;height:60px;box-sizing:border-box;overflow:auto;border-bottom:1px solid #dae6e7}}small{{color:#007e72;padding-right:20px}}iframe{{border:none;display:block;width:100%;height:calc(100dvh - 60px)}}</style><header><small>ScholarLens · Offline</small><b>{title}</b></header><iframe sandbox="allow-scripts" referrerpolicy="no-referrer" title="{title}" srcdoc="{body}"></iframe></html>"""
