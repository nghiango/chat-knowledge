import test from 'node:test'
import assert from 'node:assert/strict'
import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'

test('Markdown keeps code literal and isolates Mermaid previews', async t => {
  const vite = await createServer({
    configFile: false,
    server: { middlewareMode: true, ws: false, watch: null },
    optimizeDeps: { noDiscovery: true }
  })
  t.after(() => vite.close())
  const { default: Answer, Passage } = await vite.ssrLoadModule('/Answer.jsx')
  const render = (text, component = Answer) =>
    renderToStaticMarkup(React.createElement(component, null, text))
  assert.match(render('`inline`'), /<code>inline<\/code>/)
  assert.match(render('```java\nclass Test {}\n```'), /hljs-keyword/)
  assert.match(render('```other\n<img src=x>\n```'), /&lt;img src=x&gt;/)
  assert.doesNotMatch(render('```mermaid\n%%{init: {}}%%\n```'), /<iframe/)
  const preview = render('~~~mermaid\nflowchart LR\n A --> B\n~~~', Passage)
  assert.match(preview, /Original text/)
  assert.match(preview, /sandbox="allow-scripts"/)
  assert.doesNotMatch(preview, /flowchart LR/)
  assert.doesNotMatch(render('```mermaid\nflowchart LR', Passage), /<iframe/)
})
