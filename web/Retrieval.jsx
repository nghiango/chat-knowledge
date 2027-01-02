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

const steps = {
  fact_search: 'Searched for a planned fact', fact_missing: 'A required fact lacked evidence',
  facts_covered: 'Found evidence for both facts', plan_verified: 'Verified both statements',
  plan_rejected: 'Combined answer failed review', plan_unavailable: 'Evidence planning unavailable',
  linked_steps: 'Checking related steps', condition_check: 'Checking the conditional outcome',
  refine_unavailable: 'Explanation check unavailable', refine_rejected: 'Explanation failed review',
  refine_verified: 'Explanation verified',
  knowledge_gap: 'Evidence check stopped generation', index_match: 'Additional index matches',
  index_excerpt: 'Relevant source excerpts',
  alternative_search: 'Alternative technical terms', recovery_candidates: 'Alternative excerpts reviewed',
  recovery_verified: 'Source excerpts verified', recovery_unavailable: 'Recovery unavailable',
  detail_search: 'Focused search for missing details', detail_candidates: 'Relevant source excerpts',
  detail_verified: 'Verified excerpt selected', detail_unavailable: 'Detail check unavailable',
  context: 'Passages supplied', declined: 'Model declined', invalid_json: 'Incomplete model response',
  verification_failed: 'Evidence check failed', grounding_failed: 'Fact check failed',
  verified: 'Evidence check passed', extract_retry: 'Source sentences offered',
  extracted: 'Source sentences selected', no_extract: 'No supported excerpt',
  invalid_draft: 'Unusable draft', incomplete: 'Incomplete answer', review_failed: 'Review rejected answer'
}

const routes = { planned: 'Evidence plan', refined: 'Refined explanation', recovery: 'Alternative search', focused: 'Classic → Focused search', classic: 'Classic', agentic: 'Agentic', escalated: 'Classic → Agentic' }
const reasons = {
  related_facts: 'Verified each part against its own passage',
  complementary: 'Connected related steps from the sources', condition: 'Made the conditional outcome explicit',
  knowledge_gap: 'insufficient coverage before generation', index_match: 'relevant evidence found beyond the initial results',
  recovered: 'verified excerpts resolved an initial refusal', incomplete: 'verified excerpts improved the initial answer',
  missing_detail: 'source excerpt covers a missing detail',
  multi_part: 'comparison or multiple questions', accepted: 'initial response retained',
  insufficient: 'initial answer unavailable', no_evidence: 'no eligible evidence',
  weak_coverage: 'low evidence coverage', conflict: 'conflicting sources',
  partial: 'partial answer', short_explanation: 'brief explanation', timeout: 'time limit reached'
}

export default function Retrieval({ data }) {
  if (!data) return null
  return <details className="retrieval">
    <summary>{data.routing && <>Adaptive · {routes[data.routing.route]} · </>}Retrieval confidence · {data.level} · {percent(data.coverage)} term coverage</summary>
    <p>{outcomes[data.outcome] || data.outcome}. Confidence estimates retrieval relevance, not factual accuracy.</p>
    {data.routing && <p>Routing · {reasons[data.routing.reason] || data.routing.reason} · {data.attempts.length} total searches</p>}
    {data.plan && <p><strong>{data.plan.strategy}</strong> · {data.plan.automatic ? 'Auto' : 'Custom'} · {
      data.plan.searches ?? (data.attempts.length - (data.routing?.route === 'escalated' ? (data.steps?.some(s => s.event === 'detail_search') ? 2 : 1) : 0))} of {data.plan.budget} searches used · {data.plan.stop}</p>}
    {data.steps?.length > 0 && <details>
      <summary>Answer checks</summary>
      <ol>{data.steps.map(({ event, passages }, i) => <li key={i}>
        {steps[event] || event}{passages > 0 && ' · ' + passages}
      </li>)}</ol>
    </details>}
    {data.model && <p><strong>Answer model</strong> {data.model}</p>}
    {data.timing && <p><strong>Response time</strong> {data.timing.totalMs} ms
      {data.timing.stages && <> · {data.timing.claimCalls} claim review calls<br />
        {Object.entries(data.timing.stages).map(([name, ms]) => name + ' ' + ms + ' ms').join(' · ')}</>}
    </p>}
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
    {scores.passage != null && ' · Passage score ' + scores.passage.toFixed(3) + ' · Original rank ' + scores.originalRank}
    {scores.reranker != null && ' · Reranker ' + scores.reranker.toFixed(4)}
  </small>
}
