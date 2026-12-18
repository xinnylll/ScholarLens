"""Create a portable document for the same sandbox used by QA and the web client."""

import json, os, secrets, shutil, subprocess
from .data import ROOT
from .vis.dependencies import REGISTRY, read_bundle, required
from functools import lru_cache


def vendor(name):
    """Compatibility for the legacy test template."""
    return read_bundle(next(k for k, s in REGISTRY.items() if s["file"] == name + ".js"))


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
            [shutil.which("node") or "node", "scripts/js-policy.mjs", "--check", "--references"],
            input=code.encode(), capture_output=True, timeout=10, cwd=ROOT, env=env,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ValueError("Renderer parser unavailable") from e
    if check.returncode:
        raise ValueError(check.stdout.decode(errors="replace")[:180] or "Renderer rejected")
    try:
        report = json.loads(check.stdout)
        if report["status"] != "OK":
            raise ValueError
        return tuple((key, tuple(lines)) for key, lines in report["references"].items())
    except (AttributeError, KeyError, TypeError, ValueError):
        raise ValueError("Invalid renderer parser report") from None


def missing_aliases(code, design):
    """Explain a failed execution without blocking working renderers or loading other packages."""
    supplied = {spec["alias"] for spec in required(design).values()}
    return {key: lines for key, lines in validate(code) if key not in supplied}


def uses_surface(design):
    return (design.get("renderer") in ("canvas", "webgl")
            or any(mark.get("tag") == "canvas" for mark in design.get("marks", ())))


def render_arguments(design):
    names = ["container", "tables", "width", "height", "mark", "pick", "hierarchy",
             "nextFrame", "grammar", "relation"]
    if uses_surface(design):
        names.append("surface")
    return names + [spec["alias"] for spec in required(design).values()]


# Only preflight instruments the supplied library functions. Never wrap or
# modify the shared vendor bundles, and never change user-visible row order.
PROBE = """
function observe(lib, namespace, names, seen){
 const proxy=typeof lib==='function'?new Proxy(lib,{
   construct(target,args){seen.add(namespace);return Reflect.construct(target,args)},
   apply(target,receiver,args){seen.add(namespace);return Reflect.apply(target,receiver,args)}
 }):Object.create(lib);
 if(typeof lib==='function')return proxy;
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
    bundles = required(v.get("design"))
    aliases = [s["alias"] for s in bundles.values()]
    design = v.get("design") or {}
    raster = uses_surface(design)
    surface_host = ((ROOT / "engine/surface.js").read_text("utf8") if raster else
                    "const surfaces=new Set(),surfaceTargets=new WeakMap(),surface=undefined;")
    prefix = (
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
        + "\n;\n".join(read_bundle(k) for k in bundles)
        + """</script><script nonce='"""
        + nonce
        + """'>
(()=>{
const token="""
        + js(token)
        + """,source="""
        + js(v["tables"])
        + ",aliases="
        + js(aliases)
        + ",relation="
        + js(v.get("network"))
        + ",grammar="
        + js(design.get("grammar"))
        + ",tree="
        + js(v.get("hierarchy"))
        + ",required="
        + js(v["design"]["primitives"] if probe else None)
        + ";"
        + (PROBE if probe else "")
        + """
const send=(kind,payload)=>{if(window!==parent)parent.postMessage({token,kind,payload},'*')};
"""
        + ("window.onerror=(m,_,line)=>{send('error',String(m).slice(0,190)+programLocation(line));};"
           if probe else "window.onerror=(m)=>{send('error',String(m).slice(0,220));};")
        + """
const chart=document.getElementById('chart'),tip=document.getElementById('tip');
let chosen={},rows=new WeakMap(),cleanup,version=0,generation=0;
if(required)Object.defineProperty(chart,'__slBound',{value:(el,key,i)=>{
 const record=rows.get(el);return !!record&&record[0]===key&&record[1]===i;
}});
"""
        + surface_host
        + """
const names=new Map();
if(!grammar)for(const table of Object.values(source))for(const row of table){
 const name=Object.entries(row).find(([k])=>/(^|_)name$/i.test(k))?.[1];
 if(name)for(const x of Object.values(row))if(typeof x==='string'&&/^[A-Z][0-9]{6,}$/.test(x))names.set(x,name);
}
function paint(){
 for(const layer of surfaces)layer.draw();
 chart.querySelectorAll('[data-mark]').forEach(e=>{const [key,i]=rows.get(e)||[];e.classList.toggle('sl-selected',chosen[key]?.includes(i)===true)});
}
function pick(key,indices){
 if(!source[key]||!Array.isArray(indices)||indices.length>3000||indices.some(i=>!Number.isInteger(i)||!source[key][i]))return;
 chosen=indices.length?{[key]:[...new Set(indices)]}:{};paint();send('selection',chosen)
}
function mark(el,key,i,label){
 if(i==null){el.style.pointerEvents='none';return} if(!Number.isInteger(i)||!source[key]?.[i])throw Error('Invalid mark index '+key+' '+i);
 const virtual=surfaceTargets.get(el);
 if(!virtual&&chosen[key]?.includes(i))el.classList.add('sl-selected');
 const idNames=Object.values(source[key][i]).filter(x=>names.has(x)).map(x=>names.get(x));
 if(idNames.length>1&&!String(label).includes(idNames[0]))label=idNames.join(' · ')+'\\n'+label;
 if(!grammar)label=String(label).replace(/\\[?["']?W[0-9]{6,}[^\\n]{24,}/g,token?'See linked papers in Evidence':'See the embedded data');
 if(virtual){surfaceTargets.delete(el);virtual.bind(virtual.shape,key,i,label);return}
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
 const current=++generation;
 if(cleanup instanceof Function)cleanup();cleanup=null;for(const layer of surfaces)layer.dispose();rows=new WeakMap();chart.replaceChildren();tip.hidden=true;
 const tables=structuredClone(source);const width=innerWidth,height=innerHeight;
 const hierarchy=structuredClone(tree);
 let frames=0;
 const nextFrame=()=>{
   if(++frames>24)throw Error("Progressive layout frame limit reached");
   return new Promise((resolve,reject)=>requestAnimationFrame(()=>current===generation?resolve():reject(Error("Stale rendering"))));
 };
 const params={container:chart,tables,width,height,mark,pick,hierarchy,surface,nextFrame,grammar:structuredClone(grammar),relation:structuredClone(relation)};
 const calls=new Set(),groups=new Set(),leaves=new Set();
 for(const alias of aliases){
  const lib=globalThis[alias];
  if(!lib)throw Error("Missing injected library "+alias);
  params[alias]=required?observe(lib,alias,required,calls):lib;
 }
 if(required)watchTree(hierarchy,groups,leaves);
 const done=value=>{
  if(current!==generation){if(typeof value==='function')value();return}
  cleanup=value;paint();fitContent();
  send('ready',required?{calls:[...calls],groups:groups.size,leaves:leaves.size}:{});
 };
 const result=render(params);
 if(result instanceof Promise)result.then(done).catch(e=>{if(current===generation)send('error',String(e.message).slice(0,220))});
 else done(result);
}
addEventListener('message',e=>{if(e.source!==parent||e.data?.token!==token)return;
 if(e.data.kind==='reset'){chosen={};draw()}else if(e.data.kind==='highlight'){chosen=e.data.payload||{};paint()}});
addEventListener('resize',()=>{clearTimeout(version);version=setTimeout(draw,120)});
draw();
function wrapper(){
"use strict";
"""
    )
    # srcdoc line numbers include the host and injected bundles. A hoisted
    # function maps only synchronous errors inside the submitted program.
    location = ""
    if probe:
        offset = prefix.count("\n")
        length = code.replace("\r\n", "\n").replace("\r", "\n").count("\n") + 1
        location = (f"function programLocation(line){{const n=line-{offset};"
                    f"return n>0&&n<={length}?' on line '+n:''}}\n")
    return (prefix + code + """
return render;
}
function render(params){return wrapper()(params)}
""" + location + """})();
</script></body></html>"""
    )


def offline(v):
    from html import escape

    title = escape(v["title"])
    body = escape(frame(v))
    if v.get("file"):
        caption = escape(v["caption"])
        facts = v["file"]["facts"]
        detail = escape(v["method"])
        warnings = "".join("<li>" + escape(w) + "</li>" for w in v["file"]["warnings"])
        return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>
body{{margin:0;color:#153550;font:15px/1.45 system-ui,sans-serif;display:flex;height:100dvh;flex-direction:column}}
header{{border-bottom:1px solid #dce8eb;padding:12px clamp(12px,4vw,48px);overflow:auto;max-height:36dvh;overflow-wrap:anywhere}}
small,summary{{color:#056960}}h1{{font-size:clamp(17px,2.2vw,24px);margin:4px 0}}p{{margin:4px 0}}
summary{{cursor:pointer}}iframe{{display:block;border:0;width:100%;flex:1;min-height:260px}}
</style><header><small>ScholarLens · Offline · {facts["used"]:,} of {facts["scope"]:,} rows</small>
<h1>{title}</h1><p>{caption}</p><details><summary>Method and limits</summary><p>{detail}</p>
<ul>{warnings}</ul>Hover or focus to inspect. Click to select. Hold Shift to add marks.
Source rows remain in the original local session.</details></header>
<iframe sandbox="allow-scripts" referrerpolicy="no-referrer" title="{title}" srcdoc="{body}"></iframe></html>"""
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><style>body{{margin:0;font:16px Segoe UI,Arial;color:#133149}}header{{padding:15px 24px;height:60px;box-sizing:border-box;overflow:auto;border-bottom:1px solid #dae6e7}}small{{color:#007e72;padding-right:20px}}iframe{{border:none;display:block;width:100%;height:calc(100dvh - 60px)}}</style><header><small>ScholarLens · Offline</small><b>{title}</b></header><iframe sandbox="allow-scripts" referrerpolicy="no-referrer" title="{title}" srcdoc="{body}"></iframe></html>"""
