import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { applicationCounts, getWorkspace } from '../api/client'
import { getCurrentUserId } from '../utils/currentUser'
import Icon from './Icon'

const tools = [
  [
    'pipeline',
    'Weekly plan',
    'Review ranked roles and confirm your next applications.',
    '/weekly-plan',
    'Review plan',
  ],
  [
    'agent',
    'Recruiting agent',
    'Set mail rules, review replies and sync your workbook.',
    '/workspace',
    'Manage automation',
  ],
  [
    'practice',
    'Study Desk',
    'Track solved questions and practice streaks across your coding platforms.',
    '/study',
    'Open Study Desk',
  ],
]

function Diagram({ type }) {
  return (
    <div className={'tool-diagram ' + type} aria-hidden="true">
      {type === 'pipeline' ? (
        <div className="rank-diagram">
          {[80, 58, 38].map((n, i) => (
            <i key={n}>
              <b>{String(i + 1).padStart(2, '0')}</b>
              <span style={{ width: n + '%' }} />
            </i>
          ))}
        </div>
      ) : type === 'agent' ? (
        <div className="node-diagram">
          <i>
            <Icon name="mail" />
          </i>
          <b />
          <i>
            <Icon name="flow" size={24} />
          </i>
          <b />
          <i>
            <Icon name="stack" />
          </i>
        </div>
      ) : (
        <div className="code-diagram">
          <div>
            <i />
            <i />
            <i />
          </div>
          <section>
            <Icon name="code" />
            <span>
              <b />
              <b />
              <b />
            </span>
          </section>
        </div>
      )}
    </div>
  )
}

export default function Overview() {
  const id = getCurrentUserId()
  const [data, setData] = useState({})
  const [version, setVersion] = useState(0)
  useEffect(() => {
    if (!id) return
    let live = true
    Promise.allSettled([applicationCounts(id), getWorkspace(id)]).then(([apps, workspace]) => {
      if (live)
        setData({
          apps: apps.value,
          workspace: workspace.value,
          failed: apps.status === 'rejected' || workspace.status === 'rejected',
        })
    })
    return () => {
      live = false
    }
  }, [id, version])
  const workspace = data.workspace
  const states = [
    [
      'Mail monitoring',
      'Recruiting agent',
      workspace?.mail_enabled,
      workspace?.mail_error,
      '/workspace',
    ],
    [
      'Spreadsheet sync',
      'Google Sheets',
      workspace?.auto_sync,
      workspace?.sheet_error,
      '/workspace',
    ],
    [
      'Receipt acknowledgements',
      'Gmail',
      workspace?.mail_enabled && !!workspace?.ack_sender,
      workspace?.mail_error,
      '/workspace',
    ],
  ]
  const when = new Intl.DateTimeFormat(undefined, {
    month: 'long',
    day: 'numeric',
    year: 'numeric',
  }).format(new Date())
  return (
    <section className="overview">
      <header className="console-title-row">
        <div>
          <p className="date-label">{when}</p>
          <h1>Workspace overview</h1>
          <p>Manage your job search, preparation and recruiting agent.</p>
        </div>
        <Link className="action-primary" to="/profile">
          <Icon name="user" size={16} />
          {id ? 'Manage profile' : 'Set up profile'}
        </Link>
      </header>
      <div className="overview-stats">
        {[
          ['Applications', data.apps?.total, 'stack', 'all'],
          [
            'Awaiting action',
            data.apps && (data.apps.by_status.needs_action ?? 0),
            'target',
            'needs_action',
          ],
          ['Applied', data.apps && (data.apps.by_status.applied ?? 0), 'file', 'applied'],
        ].map(([label, n, icon, status]) => (
          <Link
            to={status === 'all' ? '/applications' : '/applications?status=' + status}
            key={label}
          >
            <span>
              <Icon name={icon} size={16} />
              {label}
            </span>
            <strong>{n ?? (id ? '—' : 0)}</strong>
          </Link>
        ))}
      </div>
      <h2>Workspace tools</h2>
      <div className="tool-grid">
        {tools.map(([type, name, desc, path, action]) => (
          <Link key={type} to={path} className="tool-card">
            <Diagram type={type} />
            <div className="tool-body">
              <h3>{name}</h3>
              <p>{desc}</p>
              <span>
                {action}
                <Icon name="arrow" size={15} />
              </span>
            </div>
          </Link>
        ))}
      </div>
      <div className="section-heading">
        <h2>Automation status</h2>
        <Link to="/workspace">
          Agent controls <Icon name="arrow" size={14} />
        </Link>
      </div>
      {data.failed && (
        <p role="alert">
          Some workspace data could not be loaded.{' '}
          <button onClick={() => setVersion((v) => v + 1)}>Retry</button>
        </p>
      )}
      <div className="automation-list">
        {states.map(([name, provider, on, error, path]) => (
          <Link to={path} key={name}>
            <span>
              {name}
              <small>{provider}</small>
            </span>
            <span className={'state-light' + (on ? ' enabled' : '')}>
              {error
                ? 'Needs attention'
                : !id
                  ? 'Setup required'
                  : !workspace
                    ? 'Unavailable'
                    : !workspace.paired
                      ? 'Connect account'
                      : on
                        ? 'Enabled'
                        : 'Paused'}
            </span>
            <Icon name="arrow" size={16} />
          </Link>
        ))}
      </div>
    </section>
  )
}
