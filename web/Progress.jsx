import React, { useEffect, useRef } from 'react'
import { displayPath } from './folder.js'

export function Progress({ title, detail, value, max, running }) {
  const panel = useRef(null)
  useEffect(() => {
    if (running) panel.current?.scrollIntoView({ block: 'nearest' })
  }, [running])
  const percent = Math.floor(100 * value / max)
  return <div className={'job' + (running ? ' running' : '')} ref={panel}>
    <div className="job-heading"><strong>{title}</strong><span>{percent}%</span></div>
    <progress aria-label={title} max={max} value={running && !value ? undefined : value} />
    <div role="status" aria-atomic="true">{detail}</div>
  </div>
}

export function BatchProgress({ status, items, starting }) {
  if (starting) return <Progress title="Process & index" detail="Submitting files…" value={0} max={1} running />
  const { total, finished, done, failed, steps, active, running } = status
  if (!total) return null
  const file = active && items.find(item => item.id === active[0])
  const stage = active ? (active[1] === 'processing' ? 'Processing' : 'Indexing') : 'Queued'
  const title = running ? 'Process & index' : failed ? 'Batch finished with errors' : 'Indexing complete'
  return <Progress title={title} value={steps} max={2 * total} running={running}
    detail={<>
      {running && <div>{stage}{file && ' · ' + displayPath(file)}</div>}
      {finished} of {total} finished · {done} indexed · <span className={failed ? 'job-error' : ''}>{failed} failed</span>
    </>} />
}
