import React from 'react'

const outcomes = {
  clarification: 'A topic needs clarification',
  cited_answer: 'Based on the cited passages',
  no_results: 'Search returned no passages',
  no_eligible_passage: 'No passage passed the evidence filters',
  missing_parts: 'Some parts of the question lack evidence',
  generation: 'Generation produced no usable answer',
  verification: 'The draft did not pass verification',
  retrieval: 'Retrieval stopped before an answer could be verified'
}

const percent = value => Math.round(value * 100) + '%'

export default function Retrieval({ data }) {
  if (!data) return null
  return <details className="retrieval">
    <summary>Retrieval confidence · {data.level} · {percent(data.coverage)} term coverage</summary>
    <p>{outcomes[data.outcome] || data.outcome}. Confidence estimates retrieval relevance, not factual accuracy.</p>
    {data.plan && <p><strong>{data.plan.strategy}</strong> · {data.plan.automatic ? 'Auto' : 'Custom'} · {
      data.attempts.length} of {data.plan.budget} searches used · {data.plan.stop}</p>}
    {data.missingParts?.length > 0 && <p><strong>Uncovered questions</strong> {data.missingParts.join(' · ')}</p>}
    {data.missingTerms?.length > 0 && <p><strong>Unmatched terms</strong> {data.missingTerms.join(', ')}</p>}
    {data.headingTerms?.length > 0 && <p><strong>Heading matches</strong> {data.headingTerms.join(', ')}</p>}
    {data.repeatedTerms?.length > 0 && <p><strong>Terms in multiple documents</strong> {data.repeatedTerms.join(', ')}</p>}
    {data.attempts?.length > 0 && <ol>{data.attempts.map((step, i) =>
      <li key={i}><strong>{step.query}</strong>
        {step.purpose && <div>{step.purpose}</div>}
        <div>{step.selected} selected from {step.candidates} · {percent(step.coverage)} term coverage
          {step.bestCosine != null && ' · Best cosine ' + step.bestCosine.toFixed(3)}</div>
      </li>)}</ol>}
  </details>
}

export function Scores({ scores }) {
  if (!scores) return null
  if (scores.headingPriority) return <small>Section match · {
    ['','Related wording','Parent heading','Exact heading'][scores.headingPriority]}</small>
  return <small>Hybrid score {scores.hybrid.toFixed(4)} · Vector rank contribution {scores.semantic.toFixed(4)}
    {' · Keyword ' + scores.keyword.toFixed(4) + ' · Cosine ' + scores.cosine.toFixed(4)}
    {' · Adjustments ' + scores.adjustments.toFixed(4)}
    {scores.alternative && <span> · Alternative search “{scores.alternative}”</span>}
    {scores.glossary && <span> · {scores.glossary.term} = {scores.glossary.expansion} (
      <a href={'#doc-' + scores.glossary.documentId}>source chunk {scores.glossary.chunkIndex + 1}</a>
      {', ' + scores.glossary.occurrences + ' matches'})</span>}
    {scores.fusion != null && ' · Fusion ' + scores.fusion.toFixed(4) + ' · Document bonus ' + scores.documentBonus.toFixed(4)}
    {scores.exact && ' · Exact identifier'}{scores.extraction && ' · ' + scores.extraction}
    {scores.reranker != null && ' · Reranker ' + scores.reranker.toFixed(4)}
  </small>
}
