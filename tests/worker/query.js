importScripts('/sql-wasm.js')
const ready=Promise.all([
 initSqlJs({locateFile:()=>'/sql-wasm.wasm'}),
 fetch('/workspace.db').then(r=>{if(!r.ok)throw Error('Reload the workspace to sign in.');return r.arrayBuffer()})
])
const q=s=>'"'+s.replaceAll('"','""')+'"'
self.onmessage=async({data})=>{
 let db
 try{
 const [SQL,buffer]=await ready
 db=new SQL.Database(new Uint8Array(buffer))
 db.run('PRAGMA trusted_schema=OFF;PRAGMA temp_store=MEMORY;PRAGMA hard_heap_limit=64000000')
 function attach(key,rows,cols){
   if(!cols.length||cols.length>48)throw Error('Invalid output schema')
   db.run('CREATE TEMP TABLE '+q(key)+'('+cols.map(q).join(',')+')')
   if(rows.length){
    const ps=db.prepare('INSERT INTO '+q(key)+' VALUES('+cols.map(()=>'?').join(',')+')')
    try{for(const row of rows)ps.run(cols.map(c=>row[c]??null))}finally{ps.free()}
   }
 }
 for(const [k,rows] of Object.entries(data.previous||{})){
   const cols=Object.keys(rows[0])
   attach('prev_'+k,rows,cols)
   attach('picked_'+k,(data.selection?.[k]||[]).map(i=>rows[i]),cols)
 }
 const out={}
 const entries=Object.entries(data.queries||{})
 if(!entries.length||entries.length>5)throw Error('Expected one to five named queries')
 for(const [k,sql] of entries){
   if(!/^[a-z][a-z0-9_]{0,39}$/i.test(k)||/^(?:sqlite_|prev_|picked_|constructor$|prototype$)/i.test(k))throw Error('Invalid table name')
   if(typeof sql!=='string'||sql.length>16000||!/^\s*(select|with)\b/i.test(sql)||/\b(pragma|attach|detach|load_extension|writable_schema|vacuum)\b/i.test(sql))throw Error('Read-only SELECT queries only')
   db.run('PRAGMA query_only=ON')
   const ps=db.prepare(sql)
   const rows=[],cols=ps.getColumnNames()
   try{
    if(new Set(cols.map(x=>x.toLowerCase())).size!==cols.length)throw Error('Duplicate fields')
    let bytes=0
    while(ps.step()){
     const row=ps.getAsObject()
     bytes+=JSON.stringify(row).length
     if(bytes>1000000||rows.length>=3000)throw Error('Too many results. Aggregate or limit the scope.')
     rows.push(row)
    }
   }finally{ps.free()}
   db.run('PRAGMA query_only=OFF')
   if(!rows.length)throw Error('No results. Check scope without dropping filters.')
   attach(k,rows,cols)
   out[k]=rows
 }
 postMessage({out})
 }catch(e){postMessage({error:String(e.message).slice(0,280)})}
 finally{db?.close()}
}
