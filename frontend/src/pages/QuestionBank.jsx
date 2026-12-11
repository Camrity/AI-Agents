import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { questionBankFilters, searchQuestionBank } from '../api/client'
import Icon from '../console/Icon'
import brands from '../assets/company-brands.json'
import './questionBank.css'

const periods = {
  all: 'All time',
  'thirty-days': 'Last 30 days',
  'three-months': 'Last 3 months',
  'six-months': 'Last 6 months',
  'more-than-six-months': 'Older than 6 months',
}
const defaults = {
  company: '',
  period: '',
  difficulty: '',
  search: '',
  sort: 'frequency',
  offset: 0,
}
const companyName = (slug) => brands[slug]?.name || slug.replaceAll('-', ' ')
function CompanyLogo({ slug }) {
  const index = brands[slug]?.index
  return (
    <span
      className="bank-logo"
      aria-hidden="true"
      style={
        index != null
          ? {
              backgroundImage: 'url(/company-logos.webp)',
              backgroundSize: '3200% 2100%',
              backgroundPosition:
                ((index % 32) * 100) / 31 + '% ' + (Math.floor(index / 32) * 100) / 20 + '%',
            }
          : undefined
      }
    >
      {index == null && companyName(slug).slice(0, 2).toUpperCase()}
    </span>
  )
}

function CompanyPicker({ companies, counts, selected, choose }) {
  const [term, setTerm] = useState('')
  const [limit, setLimit] = useState(6)
  const matches = useMemo(
    () =>
      companies
        .filter((slug) =>
          (companyName(slug) + ' ' + slug).toLowerCase().includes(term.trim().toLowerCase()),
        )
        .sort((a, b) => counts[b] - counts[a] || companyName(a).localeCompare(companyName(b))),
    [companies, counts, term],
  )
  return (
    <section className="bank-picker" aria-label="Company directory">
      <div className="bank-section-head">
        <h2>Companies</h2>
        <label className="bank-search">
          <Icon name="search" size={16} />
          <input
            type="search"
            aria-label="Find a company"
            placeholder="Find a company…"
            value={term}
            onChange={(e) => {
              setTerm(e.target.value)
              setLimit(6)
            }}
          />
        </label>
      </div>
      <div className="bank-company-grid">
        {matches.slice(0, limit).map((slug) => (
          <button
            key={slug}
            className="bank-company"
            aria-pressed={selected === slug}
            onClick={() => choose(selected === slug ? '' : slug)}
          >
            <CompanyLogo slug={slug} />
            <span>
              <strong>{companyName(slug)}</strong>
              <small>{counts[slug]?.toLocaleString()} questions</small>
            </span>
          </button>
        ))}
      </div>
      {!matches.length && (
        <p role="status">{companies.length ? 'No matching companies.' : 'No companies loaded.'}</p>
      )}
      <div className="bank-directory-actions">
        {matches.length > limit && (
          <button onClick={() => setLimit(limit + 24)}>Show more companies ↓</button>
        )}
        {limit > 6 && <button onClick={() => setLimit(6)}>Show fewer ↑</button>}
      </div>
    </section>
  )
}

export default function QuestionBank() {
  const [url, setUrl] = useSearchParams()
  const query = url.toString()
  const params = useMemo(() => {
    const source = new URLSearchParams(query)
    const result = Object.fromEntries(
      Object.entries(defaults).map(([k, v]) => [k, source.get(k) || v]),
    )
    result.offset = Math.max(0, parseInt(result.offset, 10) || 0)
    return result
  }, [query])
  const [filters, setFilters] = useState({ companies: [], company_counts: {}, periods: [] })
  const [response, setResponse] = useState(null)
  const [filterError, setFilterError] = useState('')
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    let active = true
    questionBankFilters()
      .then((data) => {
        if (active) {
          setFilters(data)
          setFilterError('')
        }
      })
      .catch((e) => {
        if (active) setFilterError(e.message)
      })
    return () => {
      active = false
    }
  }, [retry])
  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(
      () =>
        searchQuestionBank(params, controller.signal)
          .then((data) => {
            if (!controller.signal.aborted) setResponse({ query, data })
          })
          .catch((e) => {
            if (!controller.signal.aborted) setResponse({ query, error: e.message })
          }),
      150,
    )
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [params, query, retry])
  function change(field, value) {
    const next = new URLSearchParams(url)
    next.delete('offset')
    if (value === defaults[field]) next.delete(field)
    else next.set(field, String(value))
    setUrl(next, { replace: field === 'search', preventScrollReset: true })
  }
  const result = response?.query === query ? response.data : null
  const error = filterError || (response?.query === query && response.error)
  const chips = Object.keys(defaults).filter(
    (k) => k !== 'offset' && k !== 'sort' && params[k] !== defaults[k],
  )
  return (
    <article className="question-bank">
      <header className="bank-hero">
        <div>
          <h1>Company questions</h1>
          <p>Choose a company and open a problem to practice.</p>
          <a className="bank-download" href="/company-questions.xlsx" download>
            Download question sheet ↓
          </a>
        </div>
        <dl>
          <div>
            <dt>Questions</dt>
            <dd>{filters.questions?.toLocaleString() ?? '…'}</dd>
          </div>
          <div>
            <dt>Companies</dt>
            <dd>{filters.questions != null ? filters.companies.length : '…'}</dd>
          </div>
        </dl>
      </header>
      <CompanyPicker
        companies={filters.companies}
        counts={filters.company_counts}
        selected={params.company}
        choose={(v) => change('company', v)}
      />
      <section className="bank-library" aria-label="Question library">
        <div className="bank-section-head">
          <h2>
            {params.company ? companyName(params.company) + ' questions' : 'Question library'}
          </h2>
          <a
            className="bank-source"
            href="https://github.com/snehasishroy/leetcode-companywise-interview-questions/tree/e095c259cfd036e3ddb6886e84d7075c2faac477"
            target="_blank"
            rel="noreferrer"
          >
            July 2026 snapshot ↗
          </a>
        </div>
        <div className="bank-tools">
          <label className="bank-search">
            <Icon name="search" size={16} />
            <input
              aria-label="Search questions"
              type="search"
              placeholder="Search by title or #ID…"
              maxLength={180}
              value={params.search}
              onChange={(e) => change('search', e.target.value)}
            />
          </label>
          <label>
            Time window
            <select
              aria-label="Time window"
              value={params.period}
              onChange={(e) => change('period', e.target.value)}
            >
              <option value="">Every window</option>
              {Object.entries(periods)
                .filter(([v]) => filters.periods.includes(v))
                .map(([v, label]) => (
                  <option key={v} value={v}>
                    {label}
                  </option>
                ))}
            </select>
          </label>
          <label>
            Sort by
            <select
              aria-label="Sort by"
              value={params.sort}
              onChange={(e) => change('sort', e.target.value)}
            >
              <option value="frequency">Highest frequency</option>
              <option value="acceptance">Highest acceptance</option>
              <option value="title">Question title A–Z</option>
            </select>
          </label>
        </div>
        <div className="bank-difficulties" role="group" aria-label="Difficulty">
          {['', 'Easy', 'Medium', 'Hard'].map((d) => (
            <button
              key={d}
              aria-pressed={params.difficulty === d}
              onClick={() => change('difficulty', d)}
            >
              {d || 'All levels'}
            </button>
          ))}
        </div>
        {!!chips.length && (
          <div className="bank-chips">
            {chips.map((k) => (
              <button key={k} onClick={() => change(k, '')} aria-label={'Remove ' + k + ' filter'}>
                {k === 'company'
                  ? companyName(params[k])
                  : k === 'period'
                    ? periods[params[k]]
                    : params[k]}{' '}
                ×
              </button>
            ))}
            <button onClick={() => setUrl({})}>Clear filters</button>
          </div>
        )}
        {error && (
          <p role="alert">
            {error} <button onClick={() => setRetry((r) => r + 1)}>Retry</button>
          </p>
        )}
        <p className="bank-count" role="status">
          {result
            ? result.items.length
              ? `${params.offset + 1}–${params.offset + result.items.length} of ${result.total.toLocaleString()} company and time-window entries`
              : result.total > 0
                ? 'This page is beyond the last matching question.'
                : 'No questions match these filters.'
            : !error && 'Loading questions…'}
        </p>
        {result && !result.items.length && params.offset > 0 && result.total > 0 && (
          <button className="btn btn--secondary" onClick={() => change('offset', 0)}>
            Return to first page
          </button>
        )}
        {result?.items.length > 0 && (
          <div
            className="bank-table-scroll"
            tabIndex={0}
            role="region"
            aria-label="Matching questions"
          >
            <table>
              <thead>
                <tr>
                  {[
                    'Question',
                    'Company',
                    'Time window',
                    'Difficulty',
                    'Acceptance',
                    'Frequency',
                  ].map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {result.items.map((q) => (
                  <tr key={[q.company, q.period, q.id].join(':')}>
                    <td>
                      <a href={q.url} target="_blank" rel="noreferrer">
                        {q.title} <span>↗</span>
                      </a>
                      <small>#{q.id}</small>
                    </td>
                    <td>
                      <span className="bank-company-inline">
                        <CompanyLogo slug={q.company} />
                        {companyName(q.company)}
                      </span>
                    </td>
                    <td>{periods[q.period] || q.period}</td>
                    <td>
                      <span className={'bank-level ' + q.difficulty.toLowerCase()}>
                        {q.difficulty}
                      </span>
                    </td>
                    <td>{q.acceptance}%</td>
                    <td>
                      <span className="bank-frequency">
                        {q.frequency}%<i style={{ '--freq': q.frequency + '%' }} />
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {result && (result.total > 30 || params.offset > 0) && (
          <nav className="bank-pagination" aria-label="Question pages">
            <button
              disabled={!params.offset}
              onClick={() => change('offset', Math.max(0, params.offset - 30))}
            >
              ← Previous
            </button>
            <button
              disabled={params.offset + 30 >= result.total}
              onClick={() => change('offset', params.offset + 30)}
            >
              Next →
            </button>
          </nav>
        )}
      </section>
    </article>
  )
}
