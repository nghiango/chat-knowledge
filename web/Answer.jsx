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
