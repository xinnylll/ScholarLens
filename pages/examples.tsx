import { ArrowUpRight } from 'lucide-react'

declare const __PREVIEWS__: {
  points: [number, number, string][]
  values: number[]
  vertices: [number, string][]
  edges: [number, number][]
}
const source = __PREVIEWS__
const colors = ['#168b83', '#c08432', '#336595']

// Public sample thumbnails. Sample buttons open a source file in the reader.
// The separate replay links leave the workspace and never run an analysis.
function Scatter() {
  const {points} = source
  const xs = points.map(p => p[0]), ys = points.map(p => p[1])
  const groups = Array.from(new Set(points.map(p => p[2])))
  const x0 = Math.min(...xs), y0 = Math.min(...ys)
  const dx = Math.max(...xs) - x0, dy = Math.max(...ys) - y0
  return <svg viewBox="0 0 150 70" aria-hidden="true">
    {points.map(([x,y,k],i) => <circle key={i} fill={colors[groups.indexOf(k)]} opacity=".72"
      cx={7 + (x - x0) * 136 / dx} cy={63 - (y - y0) * 56 / dy} r="1.8"/>)}
  </svg>
}

function Series() {
  const a = source.values, lo = Math.min(...a), hi = Math.max(...a)
  const dots = a.map((v,i) => [7 + 136*i/(a.length-1), 61 - 54*(v-lo)/(hi-lo)])
  return <svg viewBox="0 0 150 70" aria-hidden="true">
    <defs><linearGradient id="tint" x1="0" x2="0" y1="0" y2="1">
      <stop stopColor="#13ac9a" stopOpacity=".25"/><stop offset="1" stopColor="#13ac9a" stopOpacity=".01"/>
    </linearGradient></defs>
    <polygon points={'7,64 ' + dots.join(' ') + ' 143,64'} fill="url(#tint)" />
    <polyline points={dots.join(' ')} stroke="#10796e" strokeWidth="2" fill="none" strokeLinejoin="round"/>
    {dots.filter((_, i) => !(i % 11)).map(([x,y],i) =>
      <circle key={i} cx={x} cy={y} fill="#0c8578" r="2.7" stroke="white" strokeWidth=".9"/>)}
  </svg>
}

function Network() {
  const {vertices, edges} = source
  const groups = Array.from(new Set(vertices.map(v => v[1])))
  const nodes = vertices.map(([degree,group], i) => {
    const side = groups.indexOf(group)
    const sorted = vertices.map(([d,g], j) => ({d,g,j})).filter(n => n.g === group).sort((a,b) => b.d-a.d)
    const rank = sorted.findIndex(n => n.j === i)
    const radius = Math.sqrt(rank / (sorted.length-1))
    return { x: (side ? 104 : 46) + radius*38*Math.cos(rank*2.4 + side),
      y: 35 + radius*30*Math.sin(rank*2.4 + side), r: 2 + degree*.22, color: side ? colors[2] : colors[0] }
  })
  return <svg viewBox="0 0 150 70" aria-hidden="true">
    {edges.map(([u,v], i) => <line key={i} x1={nodes[u].x} x2={nodes[v].x}
      y1={nodes[u].y} y2={nodes[v].y} stroke="#79a8ae" strokeWidth=".8" opacity=".71"/>)}
    {nodes.map(({x,y,r,color},i) => <circle key={i} cx={x} cy={y} r={r} fill={color} stroke="white" strokeWidth=".9"/>)}
  </svg>
}

export const samples = [
  {label: 'Palmer penguins', about: 'Measurements', file: 'penguins.csv', picture: Scatter},
  {label: 'Atmospheric CO₂', about: 'Annual means', file: 'atmosphere.xlsx', picture: Series},
  {label: 'Karate club', about: 'Social network', file: 'club.json', picture: Network},
]

export function Examples({open, disabled, replays=false}: {
  open: (name: string) => void; disabled: boolean; replays?: boolean
}) {
  return <section className="samples" aria-labelledby="sampleHeading">
    <h2 id="sampleHeading">{replays?'Recorded runs · gpt-6.2-sol':'Try an example'}</h2>
    <div className="exampleGrid">
      {samples.map(({label,about,file,picture: Picture}) => {
        const type = file.split('.')[1]
        const tile = <>
          <span className="thumbnail"><Picture /></span>
          <span><b>{label}</b><small>{type.toUpperCase()} · {replays?'Interactive replay':about}</small></span>
          <ArrowUpRight className="corner" />
        </>
        return replays
          ? <a className="sample" key={file} href={'#file-run/'+type}>{tile}</a>
          : <button type="button" className="sample" key={file} disabled={disabled} onClick={() => open(file)}>{tile}</button>
      })}
    </div>
  </section>
}
