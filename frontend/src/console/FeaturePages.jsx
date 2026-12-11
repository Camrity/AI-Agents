import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getCurrentUserId } from '../utils/currentUser'
import {
  getProfile,
  readDesk,
  reportHistory,
  generateWeeklyReport,
  latestReport,
  skillEvidence,
  rankCandidates,
} from '../api/client'
import { HandleCard, GoogleConnections } from '../components/Connections'
import ProfilePage from '../pages/ProfilePage'

function Header({ title, description }) {
  return (
    <header className="console-title-row">
      <div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
    </header>
  )
}

function DataView({ id, load, children, empty }) {
  const [state, setState] = useState({})
  const [rev, setRev] = useState(0)
  const refresh = () => setRev((v) => v + 1)
  useEffect(() => {
    if (!id) return
    let active = true
    load(id)
      .then((data) => {
        if (active) setState({ data })
      })
      .catch((error) => {
        if (active) setState({ error })
      })
    return () => {
      active = false
    }
  }, [id, load, rev])
  if (!id)
    return (
      empty || (
        <div className="empty-state">
          <h2>Create your profile</h2>
          <p>Set up a candidate profile to use this feature.</p>
          <Link to="/profile" className="action-primary">
            Set up profile
          </Link>
        </div>
      )
    )
  if (state.error)
    return (
      <p className="banner banner--error" role="alert">
        {state.error.message} <button onClick={refresh}>Retry</button>
        {state.error.status === 404 && <Link to="/profile/new">Create a profile</Link>}
      </p>
    )
  if (!state.data) return <p role="status">Loading workspace data…</p>
  return children(state.data, refresh)
}

export function ProfileSettings() {
  const id = getCurrentUserId()
  return (
    <DataView id={id} key={id} load={getProfile} empty={<ProfilePage />}>
      {(profile) => <ProfilePage key={profile.id} savedProfile={profile} />}
    </DataView>
  )
}

export function Integrations() {
  const load = useCallback((id) => readDesk(id, 'arrays'), [])
  const id = getCurrentUserId()
  return (
    <section className="feature-page">
      <Header
        title="Integrations"
        description="Manage Google permissions and import solved questions from your coding accounts."
      />
      <DataView id={id} load={load}>
        {(desk, refresh) => (
          <>
            <GoogleConnections userId={id} workbook={desk.workbook} reload={refresh} />
            <h2>Coding platforms</h2>
            <div className="handle-grid">
              {desk.connections.map((a) => (
                <HandleCard
                  key={[a.platform, a.handle, a.synced_at].join(':')}
                  account={a}
                  userId={id}
                  reload={refresh}
                />
              ))}
            </div>
          </>
        )}
      </DataView>
    </section>
  )
}

async function readReports(id) {
  const [history, evidence] = await Promise.all([reportHistory(id), skillEvidence(id)])
  const report = history.length ? await latestReport(id) : null
  return { history, report, jobs: evidence.jobs }
}

function GenerateReport({ id, refresh }) {
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  async function generate() {
    setBusy(true)
    try {
      await generateWeeklyReport(id)
      refresh()
      setMessage('Weekly report saved.')
    } catch (err) {
      setMessage(err.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="study-actions">
      <button className="action-primary" disabled={busy} onClick={generate}>
        {busy ? 'Generating…' : 'Generate this week’s report'}
      </button>
      <small role="status">{message}</small>
    </div>
  )
}

export function Reports() {
  const id = getCurrentUserId()
  return (
    <section className="feature-page">
      <Header
        title="Reports"
        description="Review weekly application outcomes and the skills missing from your ranked matches."
      />
      <DataView id={id} load={readReports}>
        {({ history, report, jobs }, refresh) => (
          <>
            <GenerateReport id={id} refresh={refresh} />
            <div className="study-card">
              <h2>Weekly history</h2>
              {history.length ? (
                <div className="report-table">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Week starting</th>
                        <th>Applications</th>
                        <th>Successful</th>
                      </tr>
                    </thead>
                    <tbody>
                      {history.map((r) => (
                        <tr key={r.id}>
                          <td>{r.week_start}</td>
                          <td>{r.total_applications}</td>
                          <td>{r.successful_applications}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p>No weekly reports have been generated for this profile.</p>
              )}
            </div>
            {report?.study_plan?.length > 0 && (
              <div className="study-card">
                <h2>Latest study plan</h2>
                {report.study_plan.map((p, i) => (
                  <p key={i}>
                    <strong>{p.skill}</strong> · {p.reason}
                  </p>
                ))}
              </div>
            )}
            <div className="study-card">
              <h2>Skill evidence</h2>
              {jobs.length ? (
                jobs.map((j) => (
                  <div key={j.job_id} className="grant-row">
                    <span>
                      {j.company_name} · {j.role_title}
                    </span>
                    <small>
                      {j.skill_gaps?.join(', ') ||
                        (j.skill_gaps ? 'Full skill match' : 'Awaiting skill evidence')}
                    </small>
                  </div>
                ))
              ) : (
                <p>Ranked matches will appear here when skill evidence is available.</p>
              )}
            </div>
          </>
        )}
      </DataView>
    </section>
  )
}

export function Shortlist() {
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    setResult(null)
    try {
      setResult(await rankCandidates(new FormData(e.currentTarget)))
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <section className="feature-page">
      <Header
        title="Hiring shortlist"
        description="Compare candidate skills against a job description."
      />
      <form className="study-card workspace-field" onSubmit={submit}>
        <label>
          Job description
          <textarea name="jd_text" rows={5} required />
        </label>
        <label>
          Candidate CSV
          <input type="file" accept=".csv,text/csv" name="file" required />
        </label>
        <p>Include name and skills columns. Quote cells containing comma-separated skills.</p>
        <label>
          Shortlist size
          <input type="number" min="1" defaultValue="5" name="shortlist_size" required />
        </label>
        <div>
          <button className="action-primary" disabled={busy}>
            {busy ? 'Ranking…' : 'Rank candidates'}
          </button>
        </div>
      </form>
      {error && <p role="alert">{error}</p>}
      {result && (
        <div className="study-card" role="status">
          <h2>Shortlist results</h2>
          <p>
            {result.shortlist.length} of {result.total_applicants} candidates
          </p>
          {result.shortlist.map((r, i) => (
            <div className="grant-row" key={i}>
              <strong>{r.name}</strong>
              <span>Score {r.score}</span>
            </div>
          ))}
        </div>
      )}
    </section>
  )
}
