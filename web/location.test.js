import test from 'node:test'
import assert from 'node:assert/strict'
import { citationLocation } from './folder.js'

test('section paths and ranges retain legacy citation labels', () => {
  assert.equal(citationLocation({chunkIndex: 0, page: 3}), 'Chunk 1 · Page 3')
  assert.equal(citationLocation({chunkIndex: 1, section: 'Guide › Memory', contextStart: 0, contextEnd: 2}),
    'Guide › Memory · Chunks 1–3')
})
