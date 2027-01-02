import Pre from './Blocks.jsx'
import React from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

export default function Answer({ children }) {
  return <div className="markdown">
    <Markdown remarkPlugins={[remarkGfm]} skipHtml disallowedElements={['img']}
      components={{ pre: Pre, a: ({ children }) => <span>{children}</span> }}>
      {children}
    </Markdown>
  </div>
}

export function Passage({ children }) {
  const [raw, setRaw] = React.useState(false)
  const fenced = /^ {0,3}(`{3,}|~{3,})[^\n]*\n[\s\S]*?^ {0,3}\1[ \t]*\r?$/m.test(children)
  return <div className="passage">
    {fenced && <button type="button" onClick={() => setRaw(!raw)}>
      {raw ? 'Preview' : 'Original text'}
    </button>}
    {fenced && !raw ? <Answer>{children}</Answer> :
      <div style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{children}</div>}
  </div>
}

export function ClaimEvidence({ data, sources }) {
  if (!data?.claims?.length) return null
  return <div className="claim-evidence">
    {data.partial && <p><strong>Partial answer.</strong>{' '}
      {data.removed > 0 && <span>Omitted {data.removed} unverified {data.removed === 1 ? 'statement' : 'statements'}. </span>}
      {data.missing.length > 0 && <span>Still unanswered — {data.missing.join(' · ')}</span>}
    </p>}
    {data.conflicts?.length > 0 && <section className="conflicts">
      <strong>Sources disagree. Check both versions before relying on this answer.</strong>
      {data.conflicts.map((pair, index) => <ul key={index}>{pair.map(item =>
        <li key={item.documentId}><a href={'#doc-' + item.documentId}>{item.filename}</a> — {item.text}</li>
      )}</ul>)}
    </section>}
    <details>
      <summary>Evidence by claim ({data.claims.length})</summary>
      <small>Check the passages below. Model reviews can miss mistakes.</small>
      {data.claims.map((claim, i) => <div className="claim" key={i}>
        <div>{claim.text}</div>
        <small>{claim.method === 'extract' ? 'Source excerpt' : 'Model reviewed'}</small>
        {claim.citations.map(id => {
          const source = sources[id - 1]
          return source && <details key={id}>
            <summary>[{id}] {source.filename} {source.section && ' · ' + source.section}</summary>
            <Passage>{source.text}</Passage>
          </details>
        })}
      </div>)}
    </details>
  </div>
}
