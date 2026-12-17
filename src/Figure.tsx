import { useRef, useEffect, useState, useMemo } from 'react'
import { LoaderCircle } from 'lucide-react'
import type { Study, Selection } from './types'
export function Figure({
  v,
  selection,
  onSelect,
  revision,
}: {
  v: Study
  selection: Selection
  onSelect: (s: Selection) => void
  revision: number
}) {
  const ref = useRef<HTMLIFrameElement>(null)
  const [src, setSrc] = useState(''),
    [error, setError] = useState(''),
    [ready, setReady] = useState(false)
  const token = useMemo(() => crypto.randomUUID(), [v.id, revision])
  useEffect(() => {
    let active = true
    setReady(false)
    setError('')
    setSrc('')
    fetch('/api/frame/' + v.id + '?token=' + token)
      .then((r) => {
        if (!r.ok) throw Error()
        return r.text()
      })
      .then((s) => {
        if (active) setSrc(s)
      })
      .catch(() => active && setError('Figure could not load. Check the local server.'))
    return () => {
      active = false
    }
  }, [token])
  useEffect(() => {
    const onMessage = (e: MessageEvent) => {
      if (e.source !== ref.current?.contentWindow || e.data?.token !== token) return
      const { kind, payload } = e.data
      if (kind === 'ready') setReady(true)
      if (kind === 'error') setError(String(payload))
      if (
        kind === 'selection' &&
        payload &&
        Object.entries(payload).every(
          ([k, a]) =>
            Array.isArray(a) &&
            a.length <= 3000 &&
            a.every((i) => Number.isInteger(i) && !!v.tables[k]?.[i]),
        )
      )
        onSelect(payload)
    }
    window.addEventListener('message', onMessage)
    return () => window.removeEventListener('message', onMessage)
  }, [token, onSelect, v])
  useEffect(() => {
    if (ready)
      ref.current?.contentWindow?.postMessage({ token, kind: 'highlight', payload: selection }, '*')
  }, [token, selection, ready])
  return (
    <div className="surface">
      {src && (
        <iframe
          ref={ref}
          title={v.title}
          sandbox="allow-scripts"
          allow="camera 'none'; microphone 'none'; geolocation 'none'; usb 'none'"
          referrerPolicy="no-referrer"
          srcDoc={src}
        />
      )}
      {(!ready || error) && (
        <div className="loader">
          {error || (
            <>
              <LoaderCircle className="spin" /> Opening figure
            </>
          )}
        </div>
      )}
    </div>
  )
}
