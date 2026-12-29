// Indexing starts after processing is complete or existing chunks are reused.
export function batchProgress(jobs) {
  const entries = Object.entries(jobs)
  let done = 0, failed = 0, steps = 0
  for (const [, stage] of entries) {
    if (stage === 'done') done++
    if (stage === 'failed') failed++
    if (stage === 'indexing') steps++
  }
  const total = entries.length
  const finished = done + failed
  steps += 2 * finished
  const active = entries.find(([, stage]) => stage === 'processing' || stage === 'indexing')
  return { total, finished, done, failed, steps, active, running: finished < total }
}
