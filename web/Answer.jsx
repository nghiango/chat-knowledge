import React from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

export default function Answer({ children }) {
  return <div className="markdown">
    <Markdown remarkPlugins={[remarkGfm]} skipHtml disallowedElements={['img']}
      components={{ a: ({ children }) => <span>{children}</span> }}>
      {children}
    </Markdown>
  </div>
}
