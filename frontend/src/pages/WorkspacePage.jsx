import { useAccount } from '../utils/account.js'
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { approveReply, getMailUpdates, getWorkspace, markUpdateRead, requestSheetSync, saveWorkspace } from '../api/client.js'
import { getCurrentUserId } from '../utils/currentUser.js'

const delivery = {
  queued: 'Reply queued', auto_queued: 'Receipt acknowledgement queued',
  sent: 'Reply sent', check_sent: 'Delivery uncertain. Check Gmail Sent before replying manually.',
}
const date = (seconds) => new Date(seconds * 1000).toLocaleString()

function Update({ item, userId, refresh, mailEnabled }) {
  const [text, setText] = useState(item.reply_text)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function act(request) {
    setBusy(true)
    setError('')
    try { await request(); await refresh() }
    catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  return (
    <article className="panel workspace-card">
      <div className="workspace-line"><strong>{item.company} · {item.role}</strong>
        <span>{item.kind} · {date(item.received_at)}</span></div>
      <h3>{item.subject}</h3>
      <div className="workspace-links">
        <a href={item.gmail_url} target="_blank" rel="noreferrer">Open in Gmail</a>
        <Link to={`/prep-guide/${item.application_id}`}>Prepare for this role</Link>
        {!item.seen && <button className="btn btn--ghost btn--sm" disabled={busy} onClick={() => act(() => markUpdateRead(userId, item.id))}>Mark read</button>}
      </div>
      {item.reply_state === 'review' && <details>
        <summary>Review reply</summary>
        <label className="workspace-field">Reply to {item.recipient}
          <textarea value={text} maxLength={5000} rows={3} onChange={(e) => setText(e.target.value)} />
        </label>
        <button className="btn btn--primary" disabled={busy || !mailEnabled || !text.trim()} onClick={() => act(() => approveReply(userId, item.id, text.trim()))}>
          Approve and send
        </button>
      </details>}
      {delivery[item.reply_state] && <p>{delivery[item.reply_state]}</p>}
      {error && <p role="alert">{error}</p>}
    </article>
  )
}

function Preferences({ settings, userId, saved }) {
  const [name, setName] = useState(settings.name)
  const [mail, setMail] = useState(settings.mail_enabled)
  const [sender, setSender] = useState(settings.ack_sender)
  const [sheet, setSheet] = useState(settings.spreadsheet_id)
  const [automatic, setAutomatic] = useState(settings.auto_sync)
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  async function save(e) {
    e.preventDefault()
    setBusy(true)
    try {
      const result = await saveWorkspace(userId, {name, mail_enabled: mail, ack_sender: sender.trim() || null,
        spreadsheet_id: sheet.trim(), auto_sync: automatic})
      saved(result)
      setMessage('Settings saved.')
    } catch (err) { setMessage(err.message) }
    finally { setBusy(false) }
  }
  return <form className="panel workspace-card" onSubmit={save}>
    <h2>Mail automation</h2>
    <label className="workspace-field">Agent name<input required maxLength={60} value={name} onChange={(e) => setName(e.target.value)} /></label>
    <label className="rule-toggle"><input type="checkbox" checked={mail} onChange={(e) => setMail(e.target.checked)} /> Monitor recruiting mail</label>
    <label className="workspace-field">Auto-acknowledge receipt for this sender (optional)
      <input type="email" value={sender} onChange={(e) => setSender(e.target.value)} placeholder="recruiter@company.com" />
    </label>
    <p className="workspace-hint">For an explicit receipt request from this verified sender, your agent can send “Thank you for the update. I confirm that I received your message.” Other replies wait for your review.</p>
    <h2 className="group-divider">Preparation workbook</h2>
    <label className="workspace-field">Google Sheet URL or ID<input value={sheet} onChange={(e) => setSheet(e.target.value)} /></label>
    <label className="rule-toggle"><input type="checkbox" checked={automatic} onChange={(e) => setAutomatic(e.target.checked)} /> Sync application status every five minutes</label>
    <p className="workspace-hint">Use an editable workbook. Your first sync adds a jobs tab and a preparation tab with space for next actions, notes and links.</p>
    <div><button className="btn btn--primary" disabled={busy}>Save settings</button></div>
    {message && <p role="status">{message}</p>}
  </form>
}

function Workspace({ userId, inboxOnly }) {
  const { user } = useAccount()
  const [key, setKey] = useState('')
  const [settings, setSettings] = useState(null)
  const [feed, setFeed] = useState(null)
  const [before, setBefore] = useState(null)
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  const refresh = useCallback(() => setRevision((r) => r + 1), [])
  useEffect(() => {
    let active = true
    let timer
    async function load() {
      try {
        const prefs = await getWorkspace(userId)
        const updates = prefs.paired ? await getMailUpdates(userId, before) : null
        if (active) { setSettings(prefs); setFeed(updates); setError('') }
      } catch (err) { if (active) setError(err.message) }
      finally { if (active) timer = setTimeout(load, 15000) }
    }
    load()
    return () => { active = false; clearTimeout(timer) }
  }, [userId, before, revision])
  async function sync() {
    try { await requestSheetSync(userId); refresh() }
    catch (err) { setError(err.message) }
  }
  return <section className="page">
    <header className="page__header"><h1 className="page__title">{inboxOnly ? 'Recruiting inbox' : 'Agent controls'}</h1>
      {settings?.paired && <p className="page__desc">{settings.name} · {settings.mail_enabled ? 'Mail monitoring enabled' : 'Mail monitoring paused'}
      {settings.mail_cursor && settings.mail_enabled ? ` · Mail window through ${date(settings.mail_cursor)}` : ''}</p>}
    </header>
    {error && <p role="alert">{error} <button onClick={refresh}>Retry</button></p>}
    {!error && !settings && <p>Loading workspace…</p>}
    {settings && <>
      {!settings.paired && <details className="panel workspace-card" open>
        <summary>{settings.credentials_present ? 'Pair this browser with your agent' : 'Connect Google on this computer'}</summary>
        <p>Enable Gmail API and Google Sheets API in a Google Cloud project. Download its Desktop app OAuth client, then run this command from the Camrity repository with your Python environment active.</p>
        <code>python -m src.workspace.google --user {userId} --client /path/to/client.json</code>
        <p>Sign in with the same email as this profile. For a direct install, run <code>python -m src.workspace.worker</code> to process mail and sheet syncs.</p>
        <form className="workspace-field" onSubmit={(e) => {
          e.preventDefault()
          sessionStorage.setItem(`camrity_workspace_${userId}`, key.trim())
          setKey('')
          refresh()
        }}>
          <label className="workspace-field">Private pairing key<input type="password" required value={key} onChange={(e) => setKey(e.target.value)} /></label>
          <button className="btn btn--primary">Pair this tab</button>
          {sessionStorage.getItem(`camrity_workspace_${userId}`) && <p>Pairing key unrecognized. Use the key from your most recent connection.</p>}
        </form>
      </details>}
      {!settings.paired && !inboxOnly && <section className="study-card"><h2>Available automations</h2><p>Pair this browser to configure your agent.</p>
        <div className="grant-row"><strong>Mail monitoring</strong><small>Recruiting notifications and reply review</small></div>
        <div className="grant-row"><strong>Google Sheets sync</strong><small>Manual or every five minutes</small></div>
      </section>}
      {settings.paired && <div className={inboxOnly ? "inbox-grid" : "workspace-grid"}>
        <section className="workspace-stack"><h2>Recruiting updates {feed && <small>({feed.unread} unread)</small>}</h2>
          {settings.mail_error && <p role="alert">{settings.mail_error}</p>}
          {feed?.items.length === 0 && <p className="panel">Matched recruiting updates will appear here when the agent finds mail for a tracked role.</p>}
          {feed?.items.map((item) => <Update key={item.id} item={item} userId={userId} refresh={refresh} mailEnabled={settings.mail_enabled} />)}
          <div className="workspace-links">{before && <button onClick={() => setBefore(null)}>Newest updates</button>}
            {feed?.next_before && <button onClick={() => setBefore(feed.next_before)}>Older updates</button>}</div>
        </section>
        {!inboxOnly && <aside className="workspace-stack">
          {user ? <Link to="/integrations">Manage Google connections</Link> : <button className="btn btn--ghost" onClick={() => {
            sessionStorage.removeItem(`camrity_workspace_${userId}`)
            setSettings(null); setFeed(null); refresh()
          }}>Lock this tab</button>}
          <Preferences settings={settings} userId={userId} saved={(prefs) => { setSettings(prefs); refresh() }} />
          {settings.spreadsheet_id && <div className="panel workspace-card"><h2>Sheet sync</h2>
            {settings.sheet_synced_at && <p>Last synced {date(settings.sheet_synced_at)}</p>}
            {settings.sheet_error && <p role="alert">{settings.sheet_error}</p>}
            <div className="workspace-links"><button className="btn btn--secondary" disabled={settings.sync_requested} onClick={sync}>
              {settings.sync_requested ? 'Sync queued' : 'Sync now'}</button>
              <a href={`https://docs.google.com/spreadsheets/d/${settings.spreadsheet_id}/edit`} target="_blank" rel="noreferrer">Open workbook</a></div>
          </div>}
        </aside>}
      </div>}
    </>}
  </section>
}

export default function WorkspacePage({inboxOnly=false}) {
  const id = getCurrentUserId()
  if (!id) return <section className="page"><h1 className="page__title">{inboxOnly ? 'Recruiting inbox' : 'Agent controls'}</h1><Link to="/profile">Create a profile to connect your workspace</Link></section>
  return <Workspace key={id} userId={id} inboxOnly={inboxOnly} />
}
