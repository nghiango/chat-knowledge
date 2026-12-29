import test from 'node:test'
import assert from 'node:assert/strict'
import { batchProgress } from './progress.js'

test('empty and completed batches stop polling', () => {
  assert.equal(batchProgress({}).running, false)
  assert.deepEqual(batchProgress({ a: 'done', b: 'failed' }), {
    total: 2, finished: 2, done: 1, failed: 1, steps: 4, active: undefined, running: false
  })
})

test('one file advances on indexing before completion', () => {
  const states = ['queued', 'processing', 'indexing', 'done'].map(stage => batchProgress({ a: stage }))
  assert.deepEqual(states.map(s => s.steps), [0, 0, 1, 2])
  assert.deepEqual(states[1].active, ['a', 'processing'])
  assert.equal(states[2].finished, 0)
})

test('a resumed mixed batch reports the active file and counts failures separately', () => {
  const status = batchProgress({ a: 'failed', b: 'indexing', c: 'done', d: 'queued' })
  assert.deepEqual(status.active, ['b', 'indexing'])
  assert.equal(status.steps, 5)
  assert.equal(status.finished, 2)
  assert.equal(status.failed, 1)
  assert.equal(status.running, true)
})
