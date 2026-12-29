import { Progress } from './Progress.jsx'
import React, { useState } from 'react'
import { inspectFolder, importFiles } from './folder.js'

export default function FolderImport({ disabled, run, upload, complete }) {
  const [entries, setEntries] = useState([])
  const [collection, setCollection] = useState('')
  const [progress, setProgress] = useState('')
  const count = entries.filter(entry => entry.selected).length
  const skipped = entries.filter(entry => entry.reason).length

  function choose(event) {
    const files = inspectFolder(event.target.files)
    event.target.value = ''
    setEntries(files)
    setCollection(files[0]?.file.webkitRelativePath?.split('/')[0].slice(0, 80) || '')
    setProgress(files.length ? '' : 'No files found.')
  }

  function submit(event) {
    event.preventDefault()
    const autoIndex = event.nativeEvent.submitter?.value !== 'only'
    run(async () => {
      const { saved, failed } = await importFiles(entries, collection, upload,
        (index, path) => setProgress({ index, path }))
      setEntries(failed)
      setProgress('')
      await complete(saved, failed.length, entries.length - count, autoIndex)
    })
  }

  if (!('webkitdirectory' in document.createElement('input'))) {
    return <small>This browser does not support folder selection. Use single-file upload above.</small>
  }

  return <form onSubmit={submit} className="folder-import">
    <label>Import folder
      <input type="file" webkitdirectory="" multiple disabled={disabled} onChange={choose} />
    </label>
    <small>Includes subfolders. Review the files before uploading. Keep this page open until uploads finish. Indexing runs in the background.</small>
    {!!entries.length && <>
      <label>Collection
        <input value={collection} maxLength={80} disabled={disabled} placeholder="Unfiled"
          onChange={e => setCollection(e.target.value)} />
      </label>
      <p>{count} selected · {skipped} skipped · Existing files are kept as separate copies.</p>
      <div className="folder-files">
        {entries.map(({ path, reason, selected, error }, index) =>
          <label key={path}>
            <input type="checkbox" checked={selected} disabled={disabled || !!reason}
              onChange={() => setEntries(list => list.map((entry, i) =>
                i === index ? { ...entry, selected: !selected } : entry))} />
            {path} {(reason || error) && <small>{reason || error}</small>}
          </label>)}
      </div>
      {count > 5000 && <p role="alert">Select up to 5,000 files for automatic indexing.</p>}
      <button disabled={disabled || !count || count > 5000}>Import, chunk &amp; index ({count})</button>{' '}
      <button disabled={disabled || !count} value="only">Import only</button>{' '}
      <button type="button" disabled={disabled} onClick={() => setEntries([])}>Cancel</button>
    </>}
    {typeof progress === 'string' ? <div role="status">{progress}</div> :
      <Progress title="Importing folder" value={progress.index} max={count} running
        detail={'Uploading ' + (progress.index + 1) + ' of ' + count + ' · ' + progress.path} />}
  </form>
}
