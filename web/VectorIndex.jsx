import React, { useEffect, useState } from 'react'

export default function VectorIndex({ id }) {
  const url = '/api/documents/' + id + '/chunks/index'
  const [status, setStatus] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    fetch(url, { signal: controller.signal })
      .then(response => {
        if (!response.ok) throw new Error()
        return response.json()
      })
      .then(setStatus)
      .catch(() => {
        if (!controller.signal.aborted) setError('Index status unavailable.')
      })
    return () => controller.abort()
  }, [url])

  async function index() {
    setBusy(true)
    setError('')
    try {
      const response = await fetch(url, { method: 'POST' })
      if (!response.ok) throw new Error()
      setStatus(await response.json())
    } catch {
      setError('Could not confirm indexing. Check Python and Ollama, then retry.')
    } finally {
      setBusy(false)
    }
  }

  return <div>
    <small role="status">{status?.count
      ? status.count + ' indexed · ' + status.model + ' · ' + status.dimensions + ' dimensions'
      : error || (status ? 'Not indexed · ' + status.model : 'Checking index…')}</small>
    <button disabled={busy || (!status && !error)} onClick={index}>
      {busy ? 'Indexing…' : status?.count ? 'Reindex' : 'Index chunks'}
    </button>
    {status?.count > 0 && error && <div role="alert">{error}</div>}
  </div>
}
