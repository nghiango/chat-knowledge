import KnowledgeGap from './KnowledgeGap.jsx'
import Retrieval, { Scores } from './Retrieval.jsx'
import { displayPath, citationLocation } from './folder.js'
import Collection from './Collection.jsx'
import Answer, { Passage, ClaimEvidence } from './Answer.jsx'
import React, { useState } from 'react'

export default function Search({ scope, setScope, names, mode, chooseMode, chatModel }) {
  const [busy, setBusy] = useState(false)
  const [answer, setAnswer] = useState('')
  const [hits, setHits] = useState([])
  const [verification, setVerification] = useState(null)
  const [trace, setTrace] = useState(null)
  const [metrics, setMetrics] = useState(null)
  const [message, setMessage] = useState('')


  async function search(event) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const query = form.get('query').trim()
    const asking = event.nativeEvent.submitter?.value === 'ask'
    setMetrics(null)
    setTrace(null)
    setVerification(null)
    setAnswer('')
    setHits([])
    if (!query) return setMessage('Enter a question or topic.')
    setBusy(true)
    setMessage(asking ? 'Reading passages and generating an answer…' : 'Searching indexed passages…')
    const started = performance.now()
    try {
      const response = await fetch(asking ? '/api/ask' : '/api/search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query, collection: scope, topK: Number(form.get('limit')),
          diagnostics: true, ...(asking ? { mode, chatModel } : {}) })
      })
      if (!response.ok) throw new Error()
      const results = await response.json()
      if (asking) {
        setTrace(results.diagnostics)
        setVerification(results.verification)
        if (results.status === 'insufficient_evidence') {
          setMessage(results.diagnostics?.gap ? 'I couldn’t verify an answer.' : 'Insufficient evidence in the indexed documents. Try searching for passages or indexing more material.')
          return
        }
        setAnswer(results.answer)
        setHits(results.sources)
        setMessage(results.status === "clarification_needed" ? "Clarification needed" : 'Answer for “' + query + '”')
        return
      }
      setMetrics({
        elapsed: Math.round(performance.now() - started),
        documents: new Set(results.map(hit => hit.documentId)).size,
        best: results.length ? Math.max(...results.map(hit => hit.score)).toFixed(3) : '—'
      })
      setHits(results)
      setMessage(results.length
        ? results.length + ' passages for “' + query + '”'
        : 'No indexed passages. Process a document and select Index chunks.')
    } catch {
      setMessage(asking ? 'Answer unavailable. Check Spring, Python and your selected Ollama model, or try Search.' :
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
      <label>Answer mode
        <select value={mode} disabled={busy} onChange={e => chooseMode(e.target.value)}>
          <option value="adaptive">Adaptive</option>
          <option value="planned">Adaptive + evidence plan (beta)</option>
          <option value="agentic">Agentic</option>
          <option value="classic">Classic</option>
        </select>
      </label>
      <button disabled={busy} value="ask">Ask</button>{' '}
      <button disabled={busy} value="search">Search</button>
      <small>{mode === 'planned' ? 'Checks each side of eligible standalone questions before answering. May add two searches.' :
        mode === 'adaptive' ? 'Adaptive Ask checks simple questions first and uses Agentic for gaps or comparisons.' :
        mode === 'agentic' ? 'Agentic Ask chooses a search limit for each question.' : 'Classic Ask uses up to five passages.'} Search returns ranked excerpts.</small>
    </form>
    <div role="status">{message}</div>
    <KnowledgeGap gap={trace?.gap} />
    <Retrieval data={trace} />
    {metrics && <small aria-label="Search performance">
      {metrics.elapsed} ms round trip · {metrics.documents} unique documents · Highest cosine {metrics.best}
    </small>}
    {answer && <article>
      <Answer>{answer}</Answer>
      <ClaimEvidence data={verification} sources={hits} />
      {hits.length > 0 && <h3>Supporting passages</h3>}
    </article>}
    {hits.map((hit, index) => <article key={hit.documentId + ':' + hit.chunkIndex}>
      <a href={'#doc-' + hit.documentId}>{displayPath(hit)}</a>
      <small>{citationLocation(hit)}
        {' · Cosine ' + hit.score.toFixed(3)}</small>
      {hit.ranking && <details>
        <summary>Why this ranked #{index + 1}</summary>
        <Scores scores={hit.scores} />
        <small>Semantic rank {hit.ranking.vectorRank} · Keyword rank {hit.ranking.keywordRank ?? 'unmatched'}
          {hit.ranking.navigation && ' · Navigation penalty'}</small>
        <small>{hit.ranking.eligible ? 'Eligible' : 'Excluded'} · {hit.ranking.evidence}
          {mode === 'classic' && index >= 5 && ' · Outside the first five passages used by Classic Ask'}</small>
      </details>}
      <Passage>{hit.text}</Passage>
    </article>)}
  </section>
}
