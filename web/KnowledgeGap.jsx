import React from 'react'
import { displayPath } from './folder.js'

const explanations = {
  empty_scope: ['No current index in this scope', 'Select another collection or process and index its Markdown files.'],
  retrieval: ['Related notes found', 'The selected passages did not cover the terms together. Inspect the related notes or search for the terms below.'],
  missing: ['Some terms were missing', 'The current index has no exact match for the terms below. Try another name or check the selected collection.'],
  fragmented: ['Evidence is scattered', 'The terms appear separately. Try asking about one concept at a time or add a note connecting them.'],
  verification: ['The answer failed verification', 'Related passages were found, but the draft could not be verified against them. Check the wording and conditions in the source.'],
  unverified: ['No verified answer', 'The search found related material, but it did not establish a complete answer. Try asking for a specific rule or example.']
}

export default function KnowledgeGap({ gap }) {
  if (!gap) return null
  const [title, reason] = explanations[gap.kind] || explanations.unverified
  const terms = (gap.missing?.length ? gap.missing : gap.concepts) || []
  const topic = terms.join(' · ')
  const count = gap.indexedDocuments
  return <section className="knowledge-gap" aria-label="Evidence check">
    <strong>{title}</strong>
    <p>{reason}</p>
    {count > 0 && topic && <p><b>{gap.missing?.length ? 'No match for' : 'Check for'}</b> {topic}</p>}
    {gap.related?.length > 0 && <>
      <b>Related notes to inspect</b>
      <ul>{gap.related.map(item => <li key={item.documentId}>
        <a href={'#doc-' + item.documentId}>{displayPath(item)}</a> · Chunk {item.chunkIndex + 1}
      </li>)}</ul>
    </>}
    {count > 0 && gap.topic === 'guarded_wait' &&
      <p>Look for a Java concurrency note explaining when a waiting thread can wake up and why it must recheck the condition.</p>}
    {count > 0 && gap.kind === 'missing' && gap.topic !== 'guarded_wait' && topic &&
      <p>{gap.topic === 'identifier' ? 'Index a configuration or reference document naming the exact identifier.' :
        'If the topic is missing, add a Markdown section with the term, its definition and an example.'}</p>}
    <small>{count} indexed {count === 1 ? 'document' : 'documents'} checked in this scope</small>
  </section>
}
