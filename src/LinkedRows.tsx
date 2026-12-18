import { useContext, useEffect, useMemo, useState } from 'react'
import { ChevronLeft, ChevronRight, Search, X } from 'lucide-react'
import type { Selection, Tables } from './types'
import { count } from './types'
import { ReviewLanguage } from './reviewLanguage'
import './linked.css'

const pageSize = 8

/** Keep original table indices even after filtering and paging. */
export function LinkedRows({tables, selection, select}:{
  tables:Tables; selection:Selection; select:(next:Selection)=>void
}) {
  const zh=useContext(ReviewLanguage)==='zh'
  const [name, choose] = useState(Object.keys(tables)[0])
  const [search, filter] = useState('')
  const [page, setPage] = useState(0)
  const picked = Object.keys(selection).find(k=>selection[k]?.length && Object.hasOwn(tables,k))
  const table = picked ?? name
  const data = tables[table] || []
  const cols = Object.keys(data[0] || {})
  const needle = search.trim().toLowerCase()
  const results = useMemo(()=>data.flatMap((row,index)=>!needle ||
    Object.values(row).some(v=>String(v??'').toLowerCase().includes(needle)) ? [index] : []),[data,needle])
  const chosen = new Set(selection[table] ?? [])
  const first = page*pageSize
  useEffect(()=>{
    if (picked) {
      choose(picked)
      const pos = results.indexOf(selection[picked][0])
      if (pos<0) filter('')
      setPage(pos<0?0:Math.floor(pos/pageSize))
    }
  },[selection,picked,results])
  function change(value:string) {
    select({})
    filter(value)
    setPage(0)
  }
  function toggle(index:number) {
    select(chosen.has(index)?{}:{[table]:[index]})
  }
  return <section className="linkedRows" aria-label={zh?'图表联动数据':'Linked rows'}>
    <div className="linkedTools">
      <select aria-label={zh?'数据表':'Result table'} value={table}
        onChange={e=>{change(''); choose(e.target.value)}}>
        {Object.entries(tables).map(([key,rows])=>
          <option key={key} value={key}>{key} ({rows.length.toLocaleString('en-US')})</option>)}
      </select>
      <label><Search/><input type="search" value={search} onChange={e=>change(e.target.value)}
        placeholder={zh?'筛选任一字段':'Filter any field'} aria-label={zh?'筛选数据行':'Filter rows'} /></label>
      <button type="button" disabled={!results.length || results.length>3000}
        onClick={()=>select({[table]:results})}>
        {zh?'标出匹配行':'Highlight matches'} ({results.length})
      </button>
      <button type="button" onClick={()=>change('')} disabled={!needle && !count(selection)}><X/>{zh?'清除':'Clear'}</button>
      <span role="status">{zh?'已选 ':'Selected '}{count(selection)}</span>
    </div>
    <div className="linkedScroll" tabIndex={0}>
      <table>
        <thead><tr><th>#</th>{cols.map(c=><th key={c}>{c}</th>)}</tr></thead>
        <tbody>{results.slice(first,first+pageSize).map(i=>
          <tr key={i} data-index={i} aria-selected={chosen.has(i)} onClick={()=>toggle(i)}>
            <td><button type="button" aria-label={(zh?'定位行 ':'Locate row ')+i}
              aria-pressed={chosen.has(i)}>{i}</button></td>
            {cols.map(k=><td key={k} title={String(data[i][k]??'')}>{String(data[i][k]??'—')}</td>)}
          </tr>)}
        </tbody>
      </table>
      {!results.length && <p>{zh?'没有匹配的记录。':'No matching rows.'}</p>}
    </div>
    <div className="linkedPages">
      <span>{zh?'索引从 0 开始，与图形绑定一致。':'Indices start at 0 and match the figure bindings.'}</span>
      <button type="button" aria-label={zh?'上一页':'Previous rows'} disabled={page===0}
        onClick={()=>setPage(page-1)}><ChevronLeft/></button>
      <span>{results.length ? first+1:0}–{Math.min(first+pageSize,results.length)} / {results.length}</span>
      <button type="button" aria-label={zh?'下一页':'Next rows'} disabled={first+pageSize>=results.length}
        onClick={()=>setPage(page+1)}><ChevronRight/></button>
    </div>
  </section>
}
