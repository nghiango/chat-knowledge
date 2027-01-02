import KnowledgeGap from './KnowledgeGap.jsx'
import Retrieval from './Retrieval.jsx'
import { displayPath, citationLocation } from './folder.js'
import { streamReply } from './stream.js'
import Collection from './Collection.jsx'
import React, { useEffect, useRef, useState } from 'react'
import { Brain, ArrowUp, BookOpen, FileText, MessageSquare, Moon, PanelLeft, Pencil, Plus,
  RefreshCw, Search as SearchIcon, Sun, Trash2, X, Activity, LibraryBig } from 'lucide-react'
import Library from './Library.jsx'
import Search from './Search.jsx'
import Answer, { Passage, ClaimEvidence } from './Answer.jsx'
import Welcome from './Welcome.jsx'
import './chat.css'

async function request(path = '', method = 'GET', data) {
  const response = await fetch('/api/chats' + path, {
    method,
    headers: data ? { 'Content-Type': 'application/json' } : {},
    body: JSON.stringify(data)
  })
  if (!response.ok) throw new Error(String(response.status))
  if (response.status !== 204) return response.json()
}

function Turn({ turn }) {
  const [selected, select] = useState(null)
  const { answer, sources } = turn.result
  const source = sources[selected]
  return <article>
    <div className="question"><Passage>{turn.query}</Passage>{turn.collection != null && <small>{turn.collection || 'Unfiled'}</small>}</div>
    <div className="reply">
      {turn.result.status === 'clarification_needed' && <small>Clarification needed</small>}
      {answer ? <Answer>{answer}</Answer> : turn.result.diagnostics?.gap ? <KnowledgeGap gap={turn.result.diagnostics.gap} /> : 'I couldn’t verify an answer from the selected documents. Check the search scope or try Search to inspect matching passages.'}
      {sources.map((item, i) => <button key={i} className="cite"
        aria-label={'Source ' + (i + 1) + ', ' + displayPath(item)} aria-expanded={i === selected}
        onClick={() => select(i === selected ? null : i)}>[{i + 1}]</button>)}
    </div>
    <ClaimEvidence data={turn.result.verification} sources={sources} />
    <Retrieval data={turn.result.diagnostics} />
    {turn.result.mode === 'agentic' && <small>Agentic · {turn.result.searches} {turn.result.searches === 1 ? 'search' : 'searches'}</small>}
    {source && <aside>
      <a href={'#doc-' + source.documentId}>{displayPath(source)}</a>
      <small>{citationLocation(source)}</small>
      <div className="reply"><Passage>{source.text}</Passage></div>
    </aside>}
  </article>
}

export default function Chat() {
  const [names, setNames] = useState([])
  const [choices, setChoices] = useState([])
  const [defaultModel, setDefaultModel] = useState('')
  const [selectedModel, setSelectedModel] = useState(() => localStorage.getItem('chatModel') || '')
  const chatModel = selectedModel !== defaultModel && choices.includes(selectedModel) ? selectedModel : undefined
  const [mode, setMode] = useState(() => {
    const saved = localStorage.getItem('ragMode')
    return ['classic', 'adaptive', 'planned'].includes(saved) ? saved : 'agentic'
  })
  function chooseMode(value) {
    setMode(value)
    localStorage.setItem('ragMode', value)
  }
  const [budget, setBudget] = useState('')
  const [scope, setScope] = useState(null)
  const [list, setList] = useState([])
  const [chat, setChat] = useState(null)
  const [draft, setDraft] = useState('')
  const [preview, setPreview] = useState('')
  const [generating, setGenerating] = useState(false)
  const stopping = useRef(false)
  const [busy, setBusy] = useState('Loading chats…')
  const [error, setError] = useState('')
  const transcript = useRef(null)
  const id = chat?.summary.id
  const memoryDialog = useRef(null)
  const [memory, setMemory] = useState([])
  const memoryPath = '/' + id + '/memory' + (scope == null ? '' : '?collection=' + encodeURIComponent(scope))
  async function inspectMemory() {
    const entries = await request(memoryPath)
    setMemory(entries.reverse())
    memoryDialog.current.showModal()
  }

  async function resetMemory() {
    if (!window.confirm('Forget the topics in this scope? Messages and citations will stay in the chat.')) return
    memoryDialog.current.close()
    await run('Resetting memory…', async () => remember(await request(memoryPath, 'DELETE')))
    setMemory([])
  }
  const [route, setRoute] = useState(location.hash)
  const page = route.startsWith('#doc') ? 'Documents' : route === '#search' ? 'Search' : 'Chat'
  const [dark, setDark] = useState(() => localStorage.theme ? localStorage.theme === 'dark' :
    matchMedia('(prefers-color-scheme: dark)').matches)
  const [mobile, setMobile] = useState(() => matchMedia('(max-width: 760px)').matches)
  const [drawer, setDrawer] = useState(false)
  const [collapsed, collapse] = useState(false)
  const [health, setHealth] = useState(null)
  const [checking, setChecking] = useState(false)
  const input = useRef(null)
  const menu = useRef(null)
  const toggle = useRef(null)
  const empty = !chat?.turns.length && !generating
  const showNav = mobile ? drawer : !collapsed

  async function check() {
    setChecking(true)
    try {
      const response = await fetch('/api/health', { signal: AbortSignal.timeout(6000) })
      const data = await response.json()
      if (data.api !== 'up') return setHealth('API offline')
      if (data.python !== 'up') return setHealth('Python offline')
      const report = await fetch('/api/diagnostics', { signal: AbortSignal.timeout(6000) })
      const models = await report.json()
      setChoices(models.chatChoices || [])
      setDefaultModel(models.chatModel || '')
      setHealth(models.ready ? 'Services online' : models.ollama === 'up' ? 'Model missing' : 'Ollama unavailable')
    } catch {
      setHealth('API offline')
    } finally {
      setChecking(false)
    }
  }

  useEffect(() => {
    const screen = matchMedia('(max-width: 760px)')
    const resize = () => { setMobile(screen.matches); setDrawer(false) }
    const navigate = () => { setRoute(location.hash); setDrawer(false) }
    screen.addEventListener('change', resize)
    window.addEventListener('hashchange', navigate)
    check()
    return () => {
      screen.removeEventListener('change', resize)
      window.removeEventListener('hashchange', navigate)
    }
  }, [])

  useEffect(() => {
    if (route.startsWith('#doc-')) document.getElementById(route.slice(1))?.scrollIntoView()
  }, [route])

  useEffect(() => {
    if (drawer) menu.current.focus()
  }, [drawer])

  function backToChat() {
    location.hash = 'chat'
    setDrawer(false)
  }

  async function run(label, action) {
    setBusy(label)
    setError('')
    try {
      await action()
    } catch (err) {
      setError(['409', '404'].includes(err.message)
        ? 'This chat changed elsewhere. Refresh chats before sending again.'
        : 'Request failed. Check the services and refresh chats before retrying.')
    } finally {
      setBusy('')
    }
  }

  function remember(next) {
    setChat(next)
    setList(current => [next.summary, ...current.filter(c => c.id !== next.summary.id)])
  }

  function restore(next) {
    setChat(next)
    setScope(next?.turns.at(-1)?.collection ?? null)
  }

  async function load() {
    const chats = await request()
    setList(chats)
    const target = chats.find(c => c.id === id) || chats[0]
    restore(target ? await request('/' + target.id) : null)
    if (target?.id !== id) setDraft('')
  }

  useEffect(() => { run('Loading chats…', load) }, [])
  useEffect(() => {
    transcript.current.scrollTop = transcript.current.scrollHeight
  }, [chat, busy, page, preview])

  function send(event) {
    event.preventDefault()
    const query = draft.trim()
    if (!query || busy) return
    run('Finding sources and writing a reply…', async () => {
      const active = chat || await request('', 'POST')
      if (!chat) remember(active)
      stopping.current = false
      try {
        const next = await streamReply(active.summary.id,
          { query, mode, chatModel, collection: scope, expectedTurns: active.turns.length,
            searchBudget: mode === 'agentic' && budget ? Number(budget) : undefined }, event => {
            setGenerating(true)
            if (event.type === 'routing') {
              setPreview('')
              setBusy(event.route === 'classic' ? 'Checking the best passages…' :
                event.route === 'planned' ? 'Checking evidence for each part…' :
                event.route === 'refined' ? 'Checking the explanation against its sources…' :
                event.route === 'recovery' ? 'Searching with alternative technical terms…' :
                event.route === 'focused' ? 'Looking for missing details…' :
                event.route === 'escalated' ? 'Checking additional evidence…' : 'Planning a multi-part answer…')
            } else if (event.type === 'agent') {
              const stages = { search: event.strategy ? event.strategy + ' · search ' + event.searches + ' of ' + event.budget
                : 'Searching documents · pass ' + event.searches,
                plan: 'Checking coverage…', synthesize: 'Writing from the evidence…', claims: 'Checking individual claims…', review: 'Checking citations…' }
              setBusy(stages[event.stage] || 'Checking evidence…')
            } else if (event.type === 'draft') {
              setPreview(event.text)
              setBusy('Draft · checking evidence…')
            } else setBusy(event.type === 'retrieving' ? 'Finding passages…' : 'Generating reply…')
          })
        if (!next) {
          if (stopping.current) return
          throw new Error('Incomplete response')
        }
        remember(next)
        setDraft('')
      } finally {
        setGenerating(false)
        setPreview('')
      }
    })
  }

  async function stop() {
    if (stopping.current) return
    stopping.current = true
    try {
      await request('/' + id + '/generation', 'DELETE')
    } catch {
      stopping.current = false
      setError('Could not confirm cancellation. Refresh chats to check the saved reply.')
    }
  }

  function rename() {
    const title = window.prompt('Chat title (up to 100 characters)', chat.summary.title)?.trim()
    if (!title) return
    if (title.length > 100) return setError('Choose a title of 100 characters or fewer.')
    run('Renaming…', async () => remember(await request('/' + id, 'PUT', { title })))
  }

  function remove() {
    if (!window.confirm('Delete “' + chat.summary.title + '” and its messages?')) return
    run('Deleting…', async () => {
      await request('/' + id, 'DELETE')
      setChat(null)
      setDraft('')
      await load()
    })
  }

  return <div className={'workspace' + (dark ? ' dark' : '')} onKeyDown={e => {
    if (e.key === 'Escape' && drawer) {
      setDrawer(false)
      requestAnimationFrame(() => toggle.current.focus())
    }
  }}>
    {drawer && <div className="scrim" onClick={() => setDrawer(false)} />}
    <nav hidden={!showNav} aria-label="Workspace">
      <div className="brand"><BookOpen />Chat Knowledge
        <button ref={menu} aria-label="Close sidebar" onClick={() => mobile ? setDrawer(false) : collapse(true)}>
          {mobile ? <X /> : <PanelLeft />}
        </button>
      </div>
      <button className="primary" disabled={!!busy} onClick={() => run('Creating…', async () => {
        remember(await request('', 'POST'))
        setDraft('')
        backToChat()
      })}><Plus />New chat</button>
      <a href="#search" aria-current={page === 'Search'} onClick={() => setDrawer(false)}><SearchIcon />Search</a>
      <a href="#documents" aria-current={page === 'Documents'} onClick={() => setDrawer(false)}><LibraryBig />Documents</a>
      <div className="sectionLabel">Recent chats
        <button title="Refresh chats" aria-label="Refresh chats" disabled={!!busy}
          onClick={() => run('Refreshing…', load)}><RefreshCw /></button>
      </div>
      <div className="history">
        {!list.length && !busy && <small>No conversations yet</small>}
        {list.map(c => <button key={c.id} disabled={!!busy} title={c.title}
          aria-current={page === 'Chat' && c.id === id} onClick={() => run('Opening…', async () => {
            restore(await request('/' + c.id))
            if (id !== c.id) setDraft('')
            backToChat()
          })}><MessageSquare /><span>{c.title}</span></button>)}
      </div>
      {choices.length > 0 && <label className="model-picker">Answer model
        <select aria-label="Answer model" value={chatModel || ''} disabled={!!busy}
          onChange={event => {
            setSelectedModel(event.target.value)
            localStorage.setItem('chatModel', event.target.value)
          }}>
          <option value="">Default · {defaultModel}</option>
          {choices.filter(name => name !== defaultModel).map(name => <option key={name}>{name}</option>)}
        </select>
      </label>}
      <button className="health" title="Check Spring, Python and Ollama" onClick={check} disabled={checking}>
        <Activity />{checking ? 'Checking services…' : health}
        <i className={health === 'Services online' ? 'online' : ''} />
      </button>
    </nav>
    <main inert={drawer}>
      <header>
        {!showNav && <button ref={toggle} aria-label="Open sidebar" onClick={() => mobile ? setDrawer(true) : collapse(false)}><PanelLeft /></button>}
        {page !== 'Chat' && <a href="#chat">Chat</a>}
        <strong>{page === 'Chat' ? chat?.summary.title || 'New chat' : page}</strong>
        {chat && page === 'Chat' && <>
          <button title="Chat memory" aria-label="Chat memory" disabled={!!busy}
            onClick={() => run('Checking sources…', inspectMemory)}><Brain /></button>
          <button title="Rename chat" aria-label="Rename chat" disabled={!!busy} onClick={rename}><Pencil /></button>
          <button title="Delete chat" aria-label="Delete chat" disabled={!!busy} onClick={remove}><Trash2 /></button>
        </>}
        <button aria-label={dark ? 'Light mode' : 'Dark mode'} title={dark ? 'Light mode' : 'Dark mode'}
          onClick={() => { localStorage.theme = dark ? 'light' : 'dark'; setDark(!dark) }}>
          {dark ? <Sun /> : <Moon />}
        </button>
      </header>
      <dialog className="memory" ref={memoryDialog} aria-labelledby="memory-title">
        <button aria-label="Close memory" onClick={() => memoryDialog.current.close()}><X /></button>
        <h2 id="memory-title">Chat memory</h2>
        <small>{scope == null ? 'All documents' : scope || 'Unfiled'}</small>
        {!memory.length ? <p>No saved topics with current sources in this scope.</p> : <>
          <h3>Active topic</h3>
          <strong>{memory[0].topic}</strong>
          <p>Use these topics to clarify follow-ups. Each answer needs fresh sources.</p>
          <h3>Conversation summary</h3>
          {memory.map((entry, i) => <details key={i}>
            <summary>{entry.topic} · {entry.intent}</summary>
            {entry.entities.length > 0 && <p>{entry.entities.join(' · ')}</p>}
            {entry.code && <code>{entry.code}</code>}
            {entry.items.length > 0 && <ol>{entry.items.map((text, j) => <li key={j}>{text}</li>)}</ol>}
          </details>)}
          <button onClick={resetMemory}>Reset memory for this scope</button>
        </>}
      </dialog>
      {error && <div role="alert">{error}</div>}
      <div hidden={page !== 'Chat'} className={'conversation' + (empty ? ' initial' : '')}>
        <div className="transcript" ref={transcript} role="log" key={id}>
          {empty && <Welcome />}
          {chat?.turns.map((turn, i) => <Turn turn={turn} key={i} />)}
          {generating && <div className="question">{draft}</div>}
          {preview && <div className="reply draft">{preview}</div>}
          {busy && <div role="status">{busy}</div>}
        </div>
        <div className="composer">
          <form onSubmit={send}>
            <textarea ref={input} aria-label="Message" placeholder={empty ? 'Ask about your documents…' : 'Ask a follow-up…'}
              rows="2" maxLength={2000} value={generating ? '' : draft} disabled={!!busy} onChange={e => setDraft(e.target.value)}
              onKeyDown={e => {
                if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault()
                  e.currentTarget.form.requestSubmit()
                }
              }} />
            <div className="tools">
              <a href="#documents" title="Open library" aria-label="Library"><FileText /></a>
              <Collection names={names} value={scope} change={setScope} />
              <select aria-label="Answer mode" value={mode} disabled={!!busy} onChange={e => chooseMode(e.target.value)}>
                <option value="adaptive">Adaptive</option>
                <option value="planned">Adaptive + evidence plan (beta)</option>
                <option value="agentic">Agentic</option>
                <option value="classic">Classic</option>
              </select>
              {mode === 'agentic' && <select aria-label="Search budget" title="Maximum searches per question"
                value={budget} disabled={!!busy} onChange={e => setBudget(e.target.value)}>
                <option value="">Auto</option>
                {[1, 2, 3, 4, 5, 6].map(n => <option key={n} value={n}>Max {n}</option>)}
              </select>}
              {generating ? <button type="button" className="primary stop" onClick={stop}>Stop</button> :
                <button className="primary" aria-label="Send" disabled={!!busy || !draft.trim()}><ArrowUp /></button>}
            </div>
          </form>
          {empty ? <div className="shortcuts">
            <a href="#documents"><Plus />Add documents</a>
            <a href="#search"><SearchIcon />Search passages</a>
          </div> : <small>Check the cited passages for accuracy.</small>}
        </div>
      </div>
      <div className="page" hidden={page !== 'Search'}><Search key={JSON.stringify(scope)} scope={scope} setScope={setScope} names={names} mode={mode} chooseMode={chooseMode} chatModel={chatModel} /></div>
      <div className="page" hidden={page !== 'Documents'}><Library setNames={setNames} route={route} /></div>
    </main>
  </div>
}
