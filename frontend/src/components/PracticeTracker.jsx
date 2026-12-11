import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import Icon from '../console/Icon'
import { HandleCard } from './Connections'
import './practiceTracker.css'

const platforms = [
  { platform: 'leetcode', name: 'LeetCode', symbol: '〈/' },
  { platform: 'codeforces', name: 'Codeforces', symbol: '▂▆▄' },
  { platform: 'gfg', name: 'GeeksforGeeks', symbol: 'G' },
  { platform: 'atcoder', name: 'AtCoder', symbol: 'AC' },
]
const dayMs = 86400000
const isoDay = (time) => new Date(time).toISOString().slice(0, 10)
const formatDay = (day) =>
  new Date(day + 'T00:00:00Z').toLocaleDateString(undefined, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  })
const monthName = new Intl.DateTimeFormat('en', { month: 'short', timeZone: 'UTC' })
const level = (count) => (count >= 8 ? 4 : count >= 4 ? 3 : count >= 2 ? 2 : count ? 1 : 0)

function Calendar({ daily, year, today, selected, onSelect }) {
  const first = Date.UTC(year, 0, 1)
  const start = first - ((new Date(first).getUTCDay() + 6) % 7) * dayMs
  const weeks = Math.ceil((Date.UTC(year + 1, 0, 1) - start) / (7 * dayMs))
  const months = []
  const cells = []
  for (let i = 0; i < weeks * 7; i++) {
    const date = new Date(start + i * dayMs)
    if (date.getUTCFullYear() !== year) {
      cells.push(<span key={i} />)
      continue
    }
    const day = isoDay(date)
    const count = daily.get(day) || 0
    if (date.getUTCDate() === 1) {
      months.push(
        <span key={day} style={{ gridColumn: Math.floor(i / 7) + 1 }}>
          {monthName.format(date)}
        </span>,
      )
    }
    const label = formatDay(day) + ' · ' + count + (count === 1 ? ' problem' : ' problems')
    cells.push(
      count ? (
        <button
          key={day}
          className="heat-cell"
          data-level={level(count)}
          title={label}
          aria-label={label}
          aria-pressed={selected === day}
          onClick={() => onSelect(day)}
        />
      ) : (
        <span
          key={day}
          className="heat-cell"
          data-level={day > today ? 'future' : 0}
          title={day <= today ? label : undefined}
        />
      ),
    )
  }
  return (
    <div
      className="calendar-scroll"
      tabIndex={0}
      role="region"
      aria-label={year + ' solve calendar'}
    >
      <div className="solve-calendar" style={{ '--weeks': weeks }}>
        <div className="calendar-months">{months}</div>
        <div className="calendar-weekdays">
          {['Mon', '', 'Wed', '', 'Fri', '', 'Sun'].map((d, i) => (
            <span key={i}>{d}</span>
          ))}
        </div>
        <div className="calendar-cells">{cells}</div>
      </div>
    </div>
  )
}

export default function PracticeTracker({ connections = [], userId, reload }) {
  const [platform, setPlatform] = useState('all')
  const [today] = useState(() => isoDay(Date.now()))
  const currentYear = Number(today.slice(0, 4))
  const [year, setYear] = useState(currentYear)
  const [selected, setSelected] = useState('')
  const [search, setSearch] = useState('')
  const [limit, setLimit] = useState(10)
  const accounts = platforms.map((p) => ({
    ...p,
    ...connections.find((a) => a.platform === p.platform),
  }))
  const allSolves = useMemo(
    () =>
      connections
        .flatMap((a) =>
          (a.solved || []).map((q) => ({
            ...q,
            platform: a.platform,
            name: a.name,
            day: q.solved_day || (q.solved_at ? isoDay(q.solved_at * 1000) : ''),
          })),
        )
        .sort(
          (a, b) =>
            b.day.localeCompare(a.day) ||
            (b.solved_at || 0) - (a.solved_at || 0) ||
            a.title.localeCompare(b.title),
        ),
    [connections],
  )
  const solves = allSolves.filter((q) => platform === 'all' || q.platform === platform)
  const daily = new Map()
  for (const q of solves) if (q.day) daily.set(q.day, (daily.get(q.day) || 0) + 1)
  let streak = 0
  let cursor = Date.parse(today)
  if (!daily.has(today)) cursor -= dayMs
  while (daily.has(isoDay(cursor))) {
    streak++
    cursor -= dayMs
  }
  const years = [
    ...new Set([
      currentYear,
      year,
      ...allSolves.filter((q) => q.day).map((q) => Number(q.day.slice(0, 4))),
    ]),
  ].sort((a, b) => b - a)
  const filtered = solves.filter(
    (q) =>
      (!selected || q.day === selected) &&
      q.title.toLowerCase().includes(search.trim().toLowerCase()),
  )
  const yearCount = [...daily].reduce(
    (sum, [day, count]) => sum + (Number(day.slice(0, 4)) === year ? count : 0),
    0,
  )
  function selectDay(day) {
    setSelected(selected === day ? '' : day)
    setSearch('')
    setLimit(10)
  }
  return (
    <section className="practice-tracker" aria-label="Practice tracker">
      <header className="tracker-intro">
        <div>
          <h1>Practice tracker</h1>
          <Link className="calendar-jump" to="/question-bank">
            Browse company questions ↗
          </Link>
          <p>Your accepted problems across LeetCode, Codeforces, AtCoder and GeeksforGeeks.</p>
        </div>
        {userId ? (
          <a className="tracker-action" href="#coding-accounts">
            <Icon name="link" size={16} /> Manage accounts
          </a>
        ) : (
          <Link className="tracker-action" to="/profile">
            <Icon name="user" size={16} /> Create your profile
          </Link>
        )}
      </header>
      <section className="activity-board">
        <div className="tracker-toolbar">
          <h2>
            <Icon name="chart" /> Solve activity
          </h2>
          <select
            aria-label="Activity platform"
            value={platform}
            onChange={(e) => {
              setPlatform(e.target.value)
              setSelected('')
              setLimit(10)
            }}
          >
            <option value="all">All platforms</option>
            {accounts.map((a) => (
              <option key={a.platform} value={a.platform}>
                {a.name}
              </option>
            ))}
          </select>
        </div>
        <dl className="solve-metrics">
          <div>
            <dt>Problems solved</dt>
            <dd>{solves.length.toLocaleString()}</dd>
          </div>
          <div>
            <dt>Active days</dt>
            <dd>{daily.size.toLocaleString()}</dd>
          </div>
          <div>
            <dt>Current streak</dt>
            <dd>
              {streak} <small>{streak === 1 ? 'day' : 'days'}</small>
            </dd>
          </div>
        </dl>
        <div className="tracker-toolbar calendar-heading">
          <h3>
            {yearCount} {yearCount === 1 ? 'problem' : 'problems'} in {year}
          </h3>
          <select
            aria-label="Calendar year"
            value={year}
            onChange={(e) => {
              setYear(Number(e.target.value))
              setSelected('')
              setLimit(10)
            }}
          >
            {years.map((y) => (
              <option key={y}>{y}</option>
            ))}
          </select>
        </div>
        <Calendar
          year={year}
          daily={daily}
          today={today}
          selected={selected}
          onSelect={selectDay}
        />
        <div className="calendar-foot">
          <span>Earliest imported acceptance per problem · UTC or GFG’s reported date</span>
          {selected && (
            <a className="calendar-jump" href="#solved-questions">
              {formatDay(selected)} · View questions ↓
            </a>
          )}
          <span className="heat-legend">
            Less{' '}
            {[0, 1, 2, 3, 4].map((n) => (
              <i key={n} className="heat-cell" data-level={n} />
            ))}{' '}
            More
          </span>
        </div>
      </section>
      <section id="coding-accounts">
        <div className="tracker-toolbar section-bar">
          <h2>Coding accounts</h2>
          <span>
            {accounts.filter((a) => a.handle).length} of {accounts.length} connected
          </span>
        </div>
        <div className="tracker-accounts">
          {accounts.map((a) => (
            <div key={a.platform} className={'tracker-account ' + a.platform}>
              <div className="platform-top">
                <span className="platform-symbol" aria-hidden="true">
                  {a.symbol}
                </span>
                <span>{a.handle ? a.count + ' solved' : 'Unlinked'}</span>
              </div>
              {userId && a.solved ? (
                <HandleCard
                  key={[a.handle, a.synced_at].join(':')}
                  account={a}
                  userId={userId}
                  reload={reload}
                  compact
                />
              ) : (
                <div className="guest-handle">
                  <h3>{a.name}</h3>
                  <Link to="/profile">Set up profile to connect ↗</Link>
                </div>
              )}
            </div>
          ))}
        </div>
      </section>
      <section className="solve-library" id="solved-questions">
        <div className="tracker-toolbar">
          <h2>Solved questions</h2>
          <label className="solve-search">
            <Icon name="search" size={15} />
            <input
              aria-label="Search solved questions"
              type="search"
              placeholder="Find a problem…"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value)
                setLimit(10)
              }}
            />
          </label>
        </div>
        {selected && (
          <button
            className="day-filter"
            onClick={() => selectDay(selected)}
            aria-label="Clear date filter"
          >
            {formatDay(selected)} ×
          </button>
        )}
        {filtered.length ? (
          <>
            <ul>
              {filtered.slice(0, limit).map((q) => (
                <li key={q.platform + q.key}>
                  <span className={'judge-tag ' + q.platform}>{q.name}</span>
                  <a href={q.url} target="_blank" rel="noreferrer">
                    {q.title} ↗
                  </a>
                  <small>{q.day ? formatDay(q.day) : 'Date unavailable'}</small>
                </li>
              ))}
            </ul>
            {filtered.length > limit && (
              <button className="text-action" onClick={() => setLimit(limit + 25)}>
                Show more questions ({filtered.length - limit})
              </button>
            )}
          </>
        ) : (
          <p>
            {search || selected
              ? 'No problems match these filters.'
              : 'Imported problems will appear here after you sync a public handle.'}
          </p>
        )}
      </section>
    </section>
  )
}
