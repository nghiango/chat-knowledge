export async function streamReply(id, payload, onEvent) {
  const response = await fetch('/api/chats/' + id + '/messages/stream', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
  if (!response.ok) throw new Error(String(response.status))
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let pending = ''
  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) return null
      const lines = (pending + value).split('\n')
      pending = lines.pop()
      for (const line of lines) {
        const event = JSON.parse(line)
        if (event.type === 'complete') return event.chat
        if (event.type === 'error') throw new Error('Inference failed')
        onEvent(event)
      }
    }
  } finally {
    reader.cancel().catch(() => {})
  }
}
