import React, { useRef, useState } from 'react'
import hljs from 'highlight.js/lib/common'
import 'highlight.js/styles/github-dark.css'
import mermaidUrl from 'mermaid/dist/mermaid.min.js?url'
import frameUrl from './diagram-frame.js?url&no-inline'

// Only bundled assets enter srcDoc. Diagram text travels separately after load.
const frame = `<!doctype html><meta http-equiv="Content-Security-Policy"
  content="default-src 'none'; script-src 'self'; style-src 'unsafe-inline'">
  <style>body{margin:0;background:white}main>svg{display:block;margin:auto;height:auto}a{pointer-events:none}</style>
  <main></main><script src="${mermaidUrl}"></script><script src="${frameUrl}"></script>`

function Diagram({ source, onError }) {
  const ref = useRef(null)
  const [height, setHeight] = useState(0)
  React.useLayoutEffect(() => {
    const timer = setTimeout(onError, 15000)
    function receive(event) {
      if (event.source !== ref.current?.contentWindow) return
      clearTimeout(timer)
      const size = event.data?.height
      if (Number.isInteger(size) && size > 0) setHeight(Math.min(size, 700))
      else onError()
    }
    window.addEventListener('message', receive)
    return () => {
      clearTimeout(timer)
      window.removeEventListener('message', receive)
    }
  }, [onError])
  return <>
    {!height && <div role="status">Drawing diagram…</div>}
    <iframe title="Mermaid diagram" sandbox="allow-scripts" srcDoc={frame}
      height={height} ref={ref} onLoad={e => e.target.contentWindow.postMessage(source, '*')} />
  </>
}

function Copy({ source }) {
  const [label, setLabel] = useState('Copy')
  React.useLayoutEffect(() => {
    if (label === 'Copy') return
    const timer = setTimeout(() => setLabel('Copy'), 2200)
    return () => clearTimeout(timer)
  }, [label])
  return <button type="button" aria-live="polite" onClick={async () => {
    try {
      await navigator.clipboard.writeText(source)
      setLabel('Copied')
    } catch {
      setLabel('Copy failed')
    }
  }}>{label}</button>
}

function Block({ source, language }) {
  const diagram = language === 'mermaid'
  const [preview, setPreview] = useState(diagram)
  const [error, setError] = useState(diagram && (source.length > 20000 || /^\s*(---|%%\{)/m.test(source)))
  const fail = React.useCallback(() => setError(true), [])
  const html = React.useMemo(() => {
    if (!diagram && source.length <= 50000 && hljs.getLanguage(language)) {
      return hljs.highlight(source, { language, ignoreIllegals: true }).value
    }
  }, [source, language, diagram])
  return <div className="code-block">
    <div className="code-tools">
      <span>{language || 'text'}</span>
      {diagram && !error && <button type="button" onClick={() => setPreview(!preview)}>
        {preview ? 'Source' : 'Diagram'}
      </button>}
      <Copy source={source} />
    </div>
    {error && <div role="status">Unable to render this diagram. Showing Mermaid source.</div>}
    {preview && !error ? <Diagram source={source} onError={fail} /> :
      <pre>{html ? <code className="hljs" dangerouslySetInnerHTML={{ __html: html }} /> :
        <code className="hljs">{source}</code>}</pre>}
  </div>
}

export default function Pre({ children }) {
  const language = children.props.className?.match(/language-(\S+)/)?.[1].toLowerCase() || ''
  const source = String(children.props.children).replace(/\n$/, '')
  return <Block key={language + '\n' + source} language={language} source={source} />
}
