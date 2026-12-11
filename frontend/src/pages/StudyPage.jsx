import { useEffect, useState } from 'react'
import { GoogleConnections } from '../components/Connections'
import PracticeTracker from '../components/PracticeTracker'
import { loadVideos, readDesk, saveNote } from '../api/client.js'
import { useAccount } from '../utils/account.js'
import { getCurrentUserId } from '../utils/currentUser.js'

function Notebook({ userId, topic, initial, onDirty }) {
  const [text, setText] = useState(initial)
  const [saved, setSaved] = useState(initial)
  const [status, setStatus] = useState('')
  const [busy, setBusy] = useState(false)
  async function save() {
    setBusy(true)
    try {
      await saveNote(userId, topic, text)
      setSaved(text)
      onDirty(false)
      setStatus('Note saved.')
    } catch (err) {
      setStatus(err.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <section className="study-card notebook">
      <h2>
        <label htmlFor="study-note">Topic notebook</label>
      </h2>
      <textarea
        id="study-note"
        rows={5}
        maxLength={12000}
        value={text}
        disabled={busy}
        placeholder="What clicked? Record a pattern, a mistake, or a question to revisit."
        onChange={(e) => {
          setText(e.target.value)
          onDirty(e.target.value !== saved)
          setStatus('')
        }}
      />
      <div className="study-actions">
        <button className="btn btn--secondary" disabled={busy || text === saved} onClick={save}>
          {busy ? 'Saving…' : 'Save note'}
        </button>
        {text !== saved && (
          <button
            className="text-action"
            disabled={busy}
            onClick={() => {
              setText(saved)
              onDirty(false)
              setStatus('Changes discarded.')
            }}
          >
            Discard edit
          </button>
        )}
        <small role="status">{status || (text !== saved && 'Unsaved changes')}</small>
      </div>
    </section>
  )
}

function Desk({ userId }) {
  const [topic, setTopic] = useState('arrays')
  const [data, setData] = useState(null)
  const [videos, setVideos] = useState(null)
  const [error, setError] = useState('')
  const [dirty, setDirty] = useState(false)
  const [revision, setRevision] = useState(0)
  const reload = () => setRevision((r) => r + 1)
  useEffect(() => {
    let active = true
    readDesk(userId, topic, true)
      .then((result) => {
        if (active) {
          setData({ ...result, topic })
          setError('')
        }
      })
      .catch((err) => {
        if (active) setError(err.message)
      })
    return () => {
      active = false
    }
  }, [topic, userId, revision])
  useEffect(() => {
    let active = true
    loadVideos(userId, topic)
      .then((result) => {
        if (active) setVideos({ ...result, topic })
      })
      .catch((err) => {
        if (active) setVideos({ topic, error: err.message })
      })
    return () => {
      active = false
    }
  }, [topic, userId, revision])
  return (
    <section className="study-page">
      {data && <PracticeTracker userId={userId} connections={data.connections} reload={reload} />}
      {new URLSearchParams(location.search).has('connection') && (
        <p className="study-alert" role="alert">
          Google did not finish connecting. Check the account and permissions, then try again.
        </p>
      )}
      {error && (
        <p role="alert">
          {error} <button onClick={reload}>Retry</button>
        </p>
      )}
      {(!data || data.topic !== topic) && !error && (
        <p role="status">Loading practice materials…</p>
      )}
      {data && (
        <>
          <section className="topic-pane">
            <h2>Practice by topic</h2>
            <div className="topic-switch" aria-label="Practice topic" role="group">
              {Object.entries(data.topics).map(([key, label]) => (
                <button
                  key={key}
                  aria-pressed={topic === key}
                  disabled={dirty && topic !== key}
                  onClick={() => setTopic(key)}
                >
                  {label}
                </button>
              ))}
            </div>
          </section>
          {data.topic === topic && (
            <div className="study-grid">
              <section className="study-card">
                <h2>Next questions</h2>
                <p>Connected platforms appear first. Imported solves are filtered out.</p>
                {data.questions.length === 0 && (
                  <p>
                    You’ve completed every suggestion for this topic. Choose another topic to
                    continue.
                  </p>
                )}
                <ul className="resource-list">
                  {data.questions.map((q) => (
                    <li key={q.platform + q.key}>
                      <a href={q.url} target="_blank" rel="noreferrer">
                        <span>
                          <small>{q.platform}</small>
                          {q.title}
                        </span>
                        <span aria-hidden="true">↗</span>
                      </a>
                    </li>
                  ))}
                </ul>
              </section>
              <section className="study-card">
                <h2>Video lessons</h2>
                {videos?.topic === topic ? (
                  <>
                    {videos.error ? (
                      <p role="alert">
                        {videos.error} <button onClick={reload}>Retry</button>
                      </p>
                    ) : (
                      <>
                        <p>{videos.source}</p>
                        <ul className="resource-list">
                          {videos.items.map((v) => (
                            <li key={v.url}>
                              <a href={v.url} target="_blank" rel="noreferrer">
                                <span>
                                  <small>{v.channel}</small>
                                  {v.title}
                                </span>
                                <span aria-hidden="true">↗</span>
                              </a>
                            </li>
                          ))}
                        </ul>
                      </>
                    )}
                  </>
                ) : (
                  <p role="status">Finding lessons…</p>
                )}
              </section>
              <Notebook
                key={topic}
                userId={userId}
                topic={topic}
                initial={data.note}
                onDirty={setDirty}
              />
              <GoogleConnections userId={userId} workbook={data.workbook} reload={reload} />
            </div>
          )}
        </>
      )}
    </section>
  )
}

export default function StudyPage() {
  const account = useAccount()
  const userId = account.user?.id ?? getCurrentUserId()
  if (!userId)
    return (
      <section className="study-page">
        <PracticeTracker />
      </section>
    )
  return <Desk key={userId} userId={userId} />
}
