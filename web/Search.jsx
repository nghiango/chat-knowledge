import Collection from './Collection.jsx'
import Answer from './Answer.jsx'
import React, { useState } from 'react'

export default function Search({ scope, setScope, names }) {
  const [busy, setBusy] = useState(false)
  const [answer, setAnswer] = useState('')
  const [hits, setHits] = useState([])
  const [message, setMessage] = useState('')


  async function search(event) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const query = form.get('query').trim()
    const asking = event.nativeEvent.submitter?.value === 'ask'
    setAnswer('')
    setHits([])
    if (!query) return setMessage('Enter a question or topic.')
    setBusy(true)
    setMessage(asking ? 'Reading passages and generating an answer…' : 'Searching indexed passages…')
    try {
      const response = await fetch(asking ? '/api/ask' : '/api/search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query, collection: scope, topK: Number(form.get('limit')) })
      })
      if (!response.ok) throw new Error()
      const results = await response.json()
      if (asking) {
        if (results.status === 'insufficient_evidence') {
          setMessage('Insufficient evidence in the indexed documents. Try searching for passages or indexing more material.')
          return
        }
        setAnswer(results.answer)
        setHits(results.sources)
        setMessage('Answer for “' + query + '”')
        return
      }
      setHits(results)
      setMessage(results.length
        ? results.length + ' passages for “' + query + '” · ranked by meaning and keyword matches'
        : 'No indexed passages. Process a document and select Index chunks.')
    } catch {
      setMessage(asking ? 'Answer unavailable. Check Python and Ollama with qwen2.5:1.5b, or try Search.' :
        'Search unavailable. Check Spring, Python and Ollama, then retry.')
    } finally {
      setBusy(false)
    }
  }

  return <section>
    <h1>Search documents</h1>
    <form onSubmit={search} role="search">
      <label>Question or topic
        <input type="search" name="query" maxLength={2000} required disabled={busy}
          placeholder="What are you looking for?" />
      </label>
      <Collection names={names} value={scope} change={setScope} />
      <label>Max results <input type="number" name="limit" min="1" max="20"
        defaultValue="5" required disabled={busy} /></label>
      <button disabled={busy} value="ask">Ask</button>{' '}
      <button disabled={busy} value="search">Search</button>
      <small>Ask uses up to five passages. Search returns ranked excerpts.</small>
    </form>
    <div role="status">{message}</div>
    {answer && <article>
      <Answer>{answer}</Answer>
      <h3>Supporting passages</h3>
    </article>}
    {hits.map(hit => <article key={hit.documentId + ':' + hit.chunkIndex}>
      <a href={'#doc-' + hit.documentId}>{hit.filename}</a>
      <small>Chunk {hit.chunkIndex + 1}{hit.page && ' · Page ' + hit.page}
        {' · Cosine ' + hit.score.toFixed(3)}</small>
      <div style={{ whiteSpace: 'pre-wrap' }}>{hit.text}</div>
    </article>)}
  </section>
}
