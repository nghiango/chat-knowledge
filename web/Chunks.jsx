import VectorIndex from './VectorIndex.jsx'
import React, { useState } from 'react'

export default function Chunks({ item }) {
  const [chunks, setChunks] = useState(null)
  const [saved, setSaved] = useState(false)
  const [position, setPosition] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const ready = saved || item.processed

  async function open() {
    setBusy(true)
    setError('')
    try {
      const response = await fetch('/api/documents/' + item.id + '/chunks', {
        method: ready ? 'GET' : 'POST'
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
      setSaved(true)
    } catch {
      setError('Could not reach the API. Try again.')
    } finally {
      setBusy(false)
    }
  }

  const chunk = chunks?.[position]
  return <>
    {ready && <VectorIndex id={item.id} />}
    {!chunks ? <>
    <button disabled={busy} onClick={open}>
      {busy ? 'Loading…' : ready ? 'View chunks' : 'Process document'}
    </button>
    <div role="alert">{error}</div>
    </> : <section>
    <div aria-live="polite">
      Chunk {position + 1} of {chunks.length}{chunk.page && ' · Page ' + chunk.page}
      <pre style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{chunk.text}</pre>
    </div>
    <button disabled={!position} onClick={() => setPosition(position - 1)}>Previous</button>{' '}
    <button disabled={position === chunks.length - 1} onClick={() => setPosition(position + 1)}>Next</button>{' '}
    <button onClick={() => setChunks(null)}>Close</button>
    </section>}
  </>
}
