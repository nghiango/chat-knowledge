export function inspectFolder(files) {
  return Array.from(files, file => {
    const path = file.webkitRelativePath || file.name
    const relativeFolder = path.split('/').slice(1, -1).join('/')
    let reason = ''
    if (path.split('/').some(part => part.startsWith('.'))) reason = 'Hidden file or folder'
    else if (!/\.(txt|md|pdf)$/i.test(file.name)) reason = 'Unsupported format'
    else if (relativeFolder.length > 1024 || /[\\:\x00-\x1f\x7f-\x9f]/.test(relativeFolder)) reason = 'Invalid folder path'
    else if (!file.size) reason = 'Empty file'
    else if (file.size > 10 * 1024 * 1024) reason = 'Over 10 MiB'
    else if (file.name.length > 255 || /[\\/\x00-\x1f\x7f-\x9f]/.test(file.name)) reason = 'Invalid filename'
    return { file, path, relativeFolder, reason, selected: !reason }
  })
}

export async function importFiles(entries, collection, upload, progress) {
  const saved = []
  const failed = []
  for (const entry of entries) {
    if (!entry.selected || entry.reason) continue
    progress(saved.length + failed.length, entry.path)
    const body = new FormData()
    body.append('file', entry.file, entry.file.name)
    body.append('relativeFolder', entry.relativeFolder)
    body.append('collection', collection.trim())
    try {
      saved.push(await upload(body))
    } catch (error) {
      failed.push({ ...entry, error: error.message === '400' ? 'Invalid file or collection' :
        'Upload unconfirmed. Check the library before retrying.' })
    }
  }
  return { saved, failed }
}

export function displayPath(item) {
  const name = item.filename ?? item.name
  return item.relativeFolder ? item.relativeFolder + '/' + name : name
}

export function batchTargets(visible, selectedIds) {
  const selected = visible.filter(item => selectedIds.has(item.id))
  return {
    count: selected.length,
    all: visible.map(item => item.id),
    selected: selected.map(item => item.id)
  }
}

export async function queueImported(saved, autoIndex, enqueue) {
  if (autoIndex && saved.length) await enqueue(saved.map(item => item.id))
}

export function citationLocation(hit) {
  const range = hit.contextEnd > hit.contextStart
    ? 'Chunks ' + (hit.contextStart + 1) + '–' + (hit.contextEnd + 1)
    : 'Chunk ' + (hit.chunkIndex + 1)
  return [hit.section, range, hit.page && 'Page ' + hit.page].filter(Boolean).join(' · ')
}
