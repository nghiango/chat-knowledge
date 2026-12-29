import test from 'node:test'
import assert from 'node:assert/strict'
import { inspectFolder, importFiles, displayPath, batchTargets, queueImported } from './folder.js'

function fixture(path, text = 'example') {
  const file = new File([text], path.split('/').pop())
  Object.defineProperty(file, 'webkitRelativePath', { value: path })
  return file
}

test('nested folder preview excludes hidden, unsupported, empty and oversized files', () => {
  const entries = inspectFolder([
    fixture('Notes/sub/A.PDF'), fixture('Notes/.git/a.txt'), fixture('Notes/.secret.md'),
    fixture('Notes/image.png'), fixture('Notes/zero.txt', ''),
    { name: 'large.txt', size: 10485761 }, fixture('Notes/b.md'), fixture('Notes/c.txt')
  ])
  assert.deepEqual(entries.filter(e => e.selected).map(e => e.path),
    ['Notes/sub/A.PDF', 'Notes/b.md', 'Notes/c.txt'])
  assert.ok(entries.filter(e => !e.selected).every(e => e.reason))
})

test('selected basenames, relative folders and collection are sent, failures do not block later files', async () => {
  const entries = inspectFolder(['a/n.txt', 'b/n.txt', 'skip.md', 'bad.pdf', 'end.txt']
    .map(path => fixture('Root/' + path, path)))
  entries[2].selected = false
  const sent = []
  const progress = []
  const { saved, failed } = await importFiles(entries, ' Notes ', async body => {
    const file = body.get('file')
    assert.equal(body.get('collection'), 'Notes')
    assert.equal(body.get('relativeFolder'), ['a', 'b', '', ''][sent.length])
    sent.push([file.name, await file.text()])
    if (file.name === 'bad.pdf') throw new Error('400')
    return { id: sent.length }
  }, index => progress.push(index))
  assert.deepEqual(progress, [0, 1, 2, 3])
  assert.deepEqual(sent, [['n.txt','a/n.txt'], ['n.txt','b/n.txt'], ['bad.pdf','bad.pdf'], ['end.txt','end.txt']])
  assert.deepEqual(saved.map(s => s.id), [1, 2, 4])
  assert.deepEqual(failed.map(e => e.path), ['Root/bad.pdf'])
})

test('paths distinguish matching basenames and keep older citations readable', () => {
  const entries = inspectFolder(['Root/a/n.txt', 'Root/b/n.txt', 'Root/n.txt'].map(path => fixture(path)))
  assert.deepEqual(entries.map(e => displayPath({name: e.file.name, relativeFolder: e.relativeFolder})),
    ['a/n.txt', 'b/n.txt', 'n.txt'])
  assert.equal(displayPath({filename: 'n.txt', relativeFolder: 'a'}), 'a/n.txt')
  assert.equal(displayPath({filename: 'n.txt'}), 'n.txt')
})

test('queue all successful imports once, including files beyond the first 100', async () => {
  const saved = Array.from({ length: 125 }, (_, id) => ({ id }))
  const calls = []
  const enqueue = ids => calls.push(ids)
  await queueImported(saved, false, enqueue)
  await queueImported([], true, enqueue)
  await queueImported(saved, true, enqueue)
  assert.deepEqual(calls, [saved.map(item => item.id)])
})

test('bulk action respects visible filters and explicit selections', () => {
  const visible = [{ id: 'a' }, { id: 'b' }]
  assert.deepEqual(batchTargets(visible, new Set()).all, ['a', 'b'])
  assert.deepEqual(batchTargets(visible, new Set(['a', 'hidden'])).selected, ['a'])
  assert.deepEqual(batchTargets(visible, new Set(['a'])).all, ['a', 'b'])
  assert.deepEqual(batchTargets([], new Set()).all, [])
})
