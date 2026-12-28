import Chunks from './Chunks.jsx'
import React, { useEffect, useState } from 'react'

export default function Library() {
  const [items, setItems] = useState(null)
  const [busy, setBusy] = useState(true)
  const [message, setMessage] = useState('')

  async function refresh() {
    setBusy(true)
    setMessage('')
    try {
      const response = await fetch('/api/documents')
      if (!response.ok) throw new Error()
      setItems(await response.json())
    } catch {
      setMessage('Could not load documents. Check Spring and refresh the library.')
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => { refresh() }, [])

  async function upload(event) {
    event.preventDefault()
    const form = event.currentTarget
    const body = new FormData(form)
    const file = body.get('file')
    if (!file.size || file.size > 10 * 1024 * 1024 || !/\.(txt|md|pdf)$/i.test(file.name)) {
      setMessage('Choose a non-empty TXT, MD or PDF file up to 10 MiB.')
      return
    }
    setBusy(true)
    setMessage('Uploading…')
    try {
      const response = await fetch('/api/documents', { method: 'POST', body })
      if (!response.ok) {
        setMessage(response.status === 400 ? 'Check the file name and type.' :
          response.status === 413 ? 'File exceeds 10 MiB.' : 'Upload failed. Check Spring and storage access.')
        return
      }
      const saved = await response.json()
      setItems(current => [saved, ...current])
      form.reset()
      setMessage('Saved ' + saved.name)
    } catch {
      setMessage('Could not confirm upload. Refresh before trying again.')
    } finally {
      setBusy(false)
    }
  }

  return <section>
    <h1>Documents</h1>
    <form onSubmit={upload}>
      <label>PDF, Markdown or text · up to 10 MiB
        <input type="file" name="file" accept=".pdf,.md,.txt" required disabled={busy} />
      </label>
      <button disabled={busy || !items}>Upload</button>
    </form>
    <div role="status">{message}</div>
    <h3>Local library {items && '(' + items.length + ')'}</h3>
    {items?.length === 0 && <p>No documents yet.</p>}
    {items?.map(item => <article key={item.id} id={'doc-' + item.id}>
      <strong>{item.name}</strong>
      <small>{item.size.toLocaleString()} bytes · {new Date(item.uploadedAt).toLocaleString()}</small>
      <Chunks item={item} />
    </article>)}
    <button disabled={busy} onClick={refresh}>Refresh library</button>
  </section>
}
