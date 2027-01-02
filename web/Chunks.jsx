import { Passage } from './Answer.jsx'
import VectorIndex from './VectorIndex.jsx'
import React, { useState } from 'react'

export default function Chunks({ item, processAndIndex }) {
  const [chunks, setChunks] = useState(null)
  const [revision, setRevision] = useState(0)
  const [position, setPosition] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const ready = revision > 0 || item.processed

  async function open(reprocess = false) {
    setBusy(true)
    setError('')
    try {
      const response = await fetch('/api/documents/' + item.id + '/chunks', {
        method: ready && !reprocess ? 'GET' : 'POST'
      })
      if (!response.ok) {
        setError(response.status === 422 ? 'No readable text. Try UTF-8 text or an unencrypted PDF with selectable text.' :
          response.status === 503 ? 'Python is unavailable or timed out. Try again.' :
          'Could not load chunks. Refresh the library and retry.')
        return
      }
      const data = await response.json()
      setChunks(data)
      setPosition(0)
      if (!ready || reprocess) setRevision(value => value + 1)
    } catch {
      setError('Could not reach the API. Try again.')
    } finally {
      setBusy(false)
    }
  }

  const chunk = chunks?.[position]
  return <>
    {ready && <VectorIndex key={revision} id={item.id} />}
    {!chunks ? <>
    {!ready && <button className="primary" disabled={busy} onClick={processAndIndex}>Process &amp; index</button>}
    <button disabled={busy} onClick={() => open()}>
      {busy ? 'Loading…' : ready ? 'View chunks' : 'Process document'}
    </button>
    {ready && <button disabled={busy} onClick={() => open(true)}>Reprocess</button>}
    <div role="alert">{error}</div>
    </> : <section>
    <div aria-live="polite">
      Chunk {position + 1} of {chunks.length}{chunk.page && ' · Page ' + chunk.page}
      {chunk.section && <small>{chunk.section}</small>}
      {chunk.parentStart != null && <small>Parent passage · chunks {chunk.parentStart + 1}–{chunk.parentEnd + 1}</small>}
      {chunk.context && <details><summary>Index context</summary>{chunk.context}</details>}
      <Passage>{chunk.text}</Passage>
    </div>
    <button disabled={!position} onClick={() => setPosition(position - 1)}>Previous</button>{' '}
    <button disabled={position === chunks.length - 1} onClick={() => setPosition(position + 1)}>Next</button>{' '}
    <button onClick={() => setChunks(null)}>Close</button>
    </section>}
  </>
}
