import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  createWorkbook,
  disconnectGrant,
  disconnectHandle,
  googleStart,
  readSolves,
  requestSheetSync,
  syncHandle,
} from '../api/client.js'
import { useAccount } from '../utils/account.js'

export function HandleCard({ account, userId, reload, compact = false }) {
  const [handle, setHandle] = useState(account.handle || '')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [problems, setProblems] = useState(account.solved)
  async function moreProblems() {
    setBusy(true)
    try {
      const page = await readSolves(userId, account.platform, problems.length)
      if (page.synced_at === account.synced_at)
        setProblems((previous) => [...previous, ...page.items])
      else reload()
    } catch (err) {
      setMessage(err.message)
    } finally {
      setBusy(false)
    }
  }
  async function update(remove) {
    setBusy(true)
    setMessage('')
    try {
      if (remove) await disconnectHandle(userId, account.platform)
      else await syncHandle(userId, account.platform, handle.trim())
      await reload()
      setMessage(remove ? 'Disconnected.' : 'Import complete.')
    } catch (err) {
      setMessage(err.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <article className="study-card handle-card">
      <h3>{account.name}</h3>
      <p>{account.coverage}</p>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          update(false)
        }}
      >
        <label>
          Public handle
          <input
            required
            maxLength={64}
            value={handle}
            onChange={(e) => setHandle(e.target.value)}
          />
        </label>
        <div className="study-actions">
          <button className="btn btn--secondary" disabled={busy}>
            {busy
              ? 'Working…'
              : account.handle === handle.trim()
                ? account.has_more
                  ? 'Import next page'
                  : 'Sync solves'
                : 'Import solves'}
          </button>
          {account.handle && (
            <button
              type="button"
              className="text-action"
              disabled={busy}
              onClick={() => update(true)}
            >
              Disconnect
            </button>
          )}
        </div>
      </form>
      {compact && account.synced_at && (
        <small>Last sync {new Date(account.synced_at * 1000).toLocaleString()}</small>
      )}
      {!compact && account.handle && (
        <details>
          <summary>
            {account.count} imported · {account.handle}
          </summary>
          <small>
            Last sync {new Date(account.synced_at * 1000).toLocaleString()}
            {account.has_more && ' · Sync again for the next page.'}
          </small>
          {account.count === 0 && <p>No accepted submissions found in this public history.</p>}
          <ul className="solved-list">
            {problems.map((q) => (
              <li key={q.key}>
                <a href={q.url} target="_blank" rel="noreferrer">
                  {q.title}
                </a>
              </li>
            ))}
          </ul>
          {problems.length < account.count && (
            <button className="text-action" disabled={busy} onClick={moreProblems}>
              Show more solves
            </button>
          )}
        </details>
      )}
      {message && <p role="status">{message}</p>}
    </article>
  )
}

export function GoogleConnections({ workbook, userId, reload }) {
  const { user, grants, refresh } = useAccount()
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  async function act(action, success) {
    setBusy(true)
    try {
      await action()
      await refresh()
      await reload()
      setMessage(success)
    } catch (err) {
      setMessage(err.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <section className="study-card">
      <h2>Google workspace</h2>
      {user ? (
        <>
          <p>{user.email}</p>
          {Object.entries({ files: 'Drive and Sheets', mail: 'Gmail' }).map(([feature, name]) => (
            <div className="grant-row" key={feature}>
              <div>
                <strong>{name}</strong>
                <small>
                  {feature === 'files'
                    ? 'Create a workbook and sync your notes and job status.'
                    : 'Read recruiting updates and reply through your agent.'}
                </small>
              </div>
              {grants[feature] ? (
                <button
                  className="text-action"
                  disabled={busy}
                  onClick={() => act(() => disconnectGrant(feature), name + ' disconnected.')}
                >
                  Disconnect {name}
                </button>
              ) : (
                <a className="btn btn--secondary" href={googleStart(feature)}>
                  Connect {name}
                </a>
              )}
            </div>
          ))}
          {grants.files && (
            <div className="study-actions">
              {workbook ? (
                <>
                  <a
                    href={`https://docs.google.com/spreadsheets/d/${workbook}/edit`}
                    target="_blank"
                    rel="noreferrer"
                  >
                    Open workbook ↗
                  </a>
                  <button
                    className="btn btn--secondary"
                    disabled={busy}
                    onClick={() =>
                      act(
                        () => requestSheetSync(userId),
                        'Sync queued. Track its progress in Workspace.',
                      )
                    }
                  >
                    Sync workbook
                  </button>
                </>
              ) : (
                <button
                  className="btn btn--primary"
                  disabled={busy}
                  onClick={() =>
                    act(() => createWorkbook(userId), 'Workbook created and queued for sync.')
                  }
                >
                  Create preparation workbook
                </button>
              )}
            </div>
          )}
        </>
      ) : (
        <p>Pair your Google account in Workspace to sync study notes and application status.</p>
      )}
      <Link to="/workspace">Workbook and mail settings →</Link>
      {message && <p role="status">{message}</p>}
    </section>
  )
}
