import Chunks from './Chunks.jsx'
import Collection from './Collection.jsx'
import React, { useEffect, useState } from 'react'

const base = '/api/documents'
async function call(path, options) {
  const response = await fetch(base + path, options)
  if (!response.ok) throw new Error(String(response.status))
  if (response.status !== 204) return response.json()
}

export default function Library({ setNames, route }) {
  const [items, setItems] = useState([])
  const [busy, setBusy] = useState(true)
  const [message, setMessage] = useState('')
  const [filter, setFilter] = useState(null)
  const [term, setTerm] = useState('')
  const [sort, setSort] = useState('Newest')
  const [selected, select] = useState([])
  const [jobs, setJobs] = useState({})
  const [revision, bump] = useState(0)
  const names = [...new Set(items.map(i => i.collection).filter(Boolean))].sort()
  const visible = items.filter(i => (filter === null || filter === i.collection) &&
    i.name.toLowerCase().includes(term.toLowerCase())).sort((a, b) => {
    if (sort === 'Name') return a.name.localeCompare(b.name)
    if (sort === 'Largest') return b.size - a.size
    return b.uploadedAt.localeCompare(a.uploadedAt)
  })

  useEffect(() => { setNames(names) }, [items])
  useEffect(() => {
    if (route.startsWith('#doc-')) {
      setFilter(null)
      setTerm('')
      requestAnimationFrame(() => document.getElementById(route.slice(1))?.scrollIntoView())
    }
  }, [route, items.length])

  async function run(action) {
    setBusy(true)
    setMessage('')
    try {
      await action()
    } catch (error) {
      setMessage(({400: 'Check the filename, collection, PDF header or UTF-8 text encoding.', 413: 'File exceeds 10 MiB.',
        503: 'Service unavailable. Check Python and retry.'})[error.message] ||
        'Could not confirm the operation. Refresh the library before retrying.')
    } finally {
      setBusy(false)
    }
  }

  async function refresh() {
    setItems(await call(''))
    select([])
    const response = await fetch('/api/jobs')
    if (!response.ok) throw new Error()
    setJobs(await response.json())
    bump(v => v + 1)
  }
  useEffect(() => { run(refresh) }, [])

  function upload(event) {
    event.preventDefault()
    const form = event.currentTarget
    const body = new FormData(form)
    const file = body.get('file')
    if (!file.size || file.size > 10 * 1024 * 1024 || !/\.(txt|md|pdf)$/i.test(file.name)) {
      setMessage('Choose a non-empty TXT, MD or PDF file up to 10 MiB.')
      return
    }
    run(async () => {
      setMessage('Uploading…')
      const saved = await call('', { method: 'POST', body })
      setItems(current => [saved, ...current])
      form.reset()
      setTerm('')
      setFilter(null)
      setMessage(saved.duplicateOf ? 'Same content as ' + saved.duplicateOf + '. Saved a separate copy.' : 'Saved ' + saved.name)
    })
  }

  function edit(item, key) {
    const value = window.prompt(key === 'name' ? 'Filename including the original extension' :
      'Collection name (up to 80 characters). Leave blank to unfile.', item[key])
    if (value === null || value === item[key]) return
    run(async () => {
      const updated = await call('/' + item.id, { method: 'PATCH', headers: {'Content-Type':'application/json'},
        body: JSON.stringify({ [key]: value }) })
      setItems(current => current.map(i => i.id === item.id ? updated : i))
      setMessage('Updated ' + updated.name)
    })
  }

  function remove(item) {
    if (!window.confirm('Permanently delete “' + item.name + '”, its chunks and all embeddings? Saved chat excerpts will remain.')) return
    run(async () => {
      await call('/' + item.id, { method: 'DELETE' })
      setItems(current => current.filter(i => i.id !== item.id))
      select(current => current.filter(id => id !== item.id))
      setMessage('Deleted ' + item.name)
    })
  }

  const stages = Object.values(jobs)
  const finished = stages.filter(stage => ['done', 'failed'].includes(stage)).length
  const running = finished < stages.length

  useEffect(() => {
    if (!running) return
    let cancelled = false
    let timer
    async function poll() {
      try {
        const response = await fetch('/api/jobs')
        if (!response.ok) throw new Error()
        const latest = await response.json()
        if (cancelled) return
        if (Object.values(latest).every(value => ['done', 'failed'].includes(value))) {
          const current = await call('')
          if (cancelled) return
          setItems(current)
          select(Object.keys(latest).filter(id => latest[id] === 'failed'))
          bump(value => value + 1)
          setJobs(latest)
          setMessage(Object.keys(latest).length ? '' : 'Server restarted. Check documents before retrying.')
          return
        }
        setJobs(latest)
        setMessage('')
      } catch {
        if (!cancelled) setMessage('Progress unavailable. Reconnecting…')
      }
      if (!cancelled) timer = setTimeout(poll, 1000)
    }
    poll()
    return () => { cancelled = true; clearTimeout(timer) }
  }, [running])

  function batch() {
    const ids = visible.filter(i => selected.includes(i.id)).map(i => i.id)
    run(async () => {
      if (ids.length > 100) return setMessage('Select at most 100 documents per batch.')
      const response = await fetch('/api/jobs', { method: 'POST',
        headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(ids) })
      if (response.status === 409) return refresh()
      if (!response.ok) throw new Error(String(response.status))
      // Poll even when a small batch finishes before the POST returns.
      setJobs(Object.fromEntries(ids.map(id => [id, 'queued'])))
    })
  }

  const count = visible.filter(i => selected.includes(i.id)).length
  return <section>
    <h1>Documents</h1>
    <form onSubmit={upload}>
      <label>PDF, Markdown or text · up to 10 MiB
        <input type="file" name="file" accept=".pdf,.md,.txt" required disabled={busy} />
      </label>
      <button disabled={busy}>Upload</button>
    </form>
    <div role="status">{message}</div>
    {stages.length > 0 && <div className="job" role="status">
      <progress value={finished} max={stages.length} /> {finished} of {stages.length} finished
      {' · '}{stages.filter(stage => stage === 'failed').length} failed
    </div>}
    <fieldset disabled={busy || running}>
      <h3>Library · {visible.length} of {items.length}</h3>
      <input type="search" aria-label="Filter filenames" placeholder="Filter filenames" value={term}
        onChange={e => { setTerm(e.target.value); select([]) }} />
      <Collection label="Filter collection" names={names} value={filter} change={value => { setFilter(value); select([]) }} />
      <select aria-label="Sort documents" value={sort} onChange={e => setSort(e.target.value)}>
        <option>Newest</option><option>Name</option><option>Largest</option>
      </select>
      <div>
        <button onClick={() => select(count === visible.length ? [] : visible.map(i => i.id))} disabled={!visible.length}>
          {count && count === visible.length ? 'Clear selection' : 'Select visible'}
        </button>
        <button disabled={!count} onClick={batch}>Process &amp; index ({count})</button>
        <button onClick={() => run(refresh)}>Refresh library</button>
      </div>
      {!visible.length && <p>{items.length ? 'No matching documents.' : 'No documents yet.'}</p>}
      {visible.map(item => <article key={item.id} id={'doc-' + item.id}>
        <label><input type="checkbox" checked={selected.includes(item.id)}
          onChange={e => select(e.target.checked ? [...selected, item.id] : selected.filter(id => id !== item.id))} />
          <strong>{item.name}</strong></label>
        <small>{item.collection || 'Unfiled'} · {item.size.toLocaleString()} bytes · {new Date(item.uploadedAt).toLocaleString()}</small>
        <div className="actions">
          <a download href={base + '/' + item.id + '/download'}>Download</a>
          <button onClick={() => edit(item, 'name')}>Rename</button>
          <button onClick={() => edit(item, 'collection')}>Move</button>
          <button onClick={() => remove(item)}>Delete</button>
        </div>
        {jobs[item.id] && <div role="status">{jobs[item.id]}</div>}
        <Chunks key={revision} item={item} />
      </article>)}
    </fieldset>
  </section>
}
