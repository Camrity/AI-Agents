import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { useAccount } from '../utils/account'
import WorkspaceUnread from '../components/WorkspaceUnread'
import { sections, destinations } from './navigation'
import Icon from './Icon'

export default function Shell({ children }) {
  const { user, signOut } = useAccount()
  const [menu, setMenu] = useState(false)
  const [query, setQuery] = useState('')
  const dialog = useRef(null)
  const directory = useRef(null)
  const menuButton = useRef(null)
  const location = useLocation()
  const navigate = useNavigate()
  const active = destinations.find(
    ([, path]) =>
      location.pathname === path || (path !== '/' && location.pathname.startsWith(path + '/')),
  )
  const results = destinations.filter(([name, , , description]) =>
    (name + ' ' + description).toLowerCase().includes(query.trim().toLowerCase()),
  )
  function search() {
    directory.current?.close()
    setQuery('')
    dialog.current.showModal()
  }
  function select(path) {
    dialog.current.close()
    directory.current.close()
    setMenu(false)
    navigate(path)
  }
  useEffect(() => {
    function keys(e) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        if (dialog.current.open) dialog.current.close()
        else search()
      } else if (e.key === 'Escape' && menu) {
        setMenu(false)
        menuButton.current?.focus()
      }
    }
    window.addEventListener('keydown', keys)
    return () => window.removeEventListener('keydown', keys)
  }, [menu])
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [location.pathname])
  return (
    <div className="console-shell">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <header className="console-bar">
        <Link className="console-brand" to="/" onClick={() => setMenu(false)}>
          <span className="brand-symbol" aria-hidden="true">
            C
          </span>
          Camrity
        </Link>
        <span className="bar-label">Workspace console</span>
        <button
          className="directory-trigger"
          aria-haspopup="dialog"
          onClick={() => directory.current.showModal()}
        >
          Features <span aria-hidden="true">⌄</span>
        </button>
        <div className="bar-account">
          <span className="account-dot" />
          {user?.name || 'Local workspace'}
          {user && <button onClick={signOut}>Sign out</button>}
        </div>
        <button
          className="drawer-button"
          ref={menuButton}
          onClick={() => setMenu(!menu)}
          aria-label={menu ? 'Close menu' : 'Menu'}
          aria-expanded={menu}
          aria-controls="console-nav"
        >
          <Icon name="menu" />
        </button>
      </header>
      {menu && (
        <button
          className="drawer-scrim"
          aria-label="Dismiss navigation"
          onClick={() => {
            setMenu(false)
            menuButton.current?.focus()
          }}
        />
      )}
      <aside className={'console-side' + (menu ? ' open' : '')} id="console-nav">
        <button className="quick-search" onClick={search}>
          <Icon name="search" size={16} /> Quick search <kbd>⌘ K</kbd>
        </button>
        <nav aria-label="Primary">
          {sections.map((group) => (
            <section key={group.label}>
              <h2>{group.label}</h2>
              {group.items.map(([label, to, icon]) => (
                <NavLink key={to} to={to} end={to === '/'} onClick={() => setMenu(false)}>
                  <Icon name={icon} />
                  {label}
                  {to === '/inbox' && <WorkspaceUnread />}
                </NavLink>
              ))}
            </section>
          ))}
        </nav>
        <Link className="side-account" to="/profile" onClick={() => setMenu(false)}>
          <span className="account-avatar">
            <Icon name="user" />
          </span>
          <span>
            {user?.name || 'Candidate profile'}
            <small>Account settings</small>
          </span>
          <span aria-hidden="true">›</span>
        </Link>
      </aside>
      <main className="console-main" id="main" tabIndex={-1}>
        <div className="console-content">
          <div className="crumb">
            <Link to="/">Workspace</Link>
            <span>/</span>
            {active?.[0] || 'Page'}
          </div>
          {children}
        </div>
      </main>
      <dialog
        className="directory-dialog"
        ref={directory}
        aria-label="Feature directory"
        onClick={(e) => {
          if (e.target === directory.current) directory.current.close()
        }}
      >
        <div className="directory-head">
          <h2>Feature directory</h2>
          <button onClick={() => directory.current.close()}>Close</button>
        </div>
        <div className="directory-grid">
          {sections.map((group) => (
            <section key={group.label}>
              <h3>{group.label}</h3>
              {group.items.map(([name, path, , description]) => (
                <button key={path} onClick={() => select(path)}>
                  <strong>{name}</strong>
                  <small>{description}</small>
                </button>
              ))}
            </section>
          ))}
        </div>
      </dialog>
      <dialog
        className="command-dialog"
        ref={dialog}
        aria-label="Search workspace"
        onClick={(e) => {
          if (e.target === dialog.current) dialog.current.close()
        }}
      >
        <div className="command-head">
          <Icon name="search" />
          <input
            aria-label="Search features"
            placeholder="Search features or actions…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && results.length) select(results[0][1])
            }}
          />
          <button onClick={() => dialog.current.close()}>Esc</button>
        </div>
        <div className="command-list">
          {results.map(([name, path, icon, description]) => (
            <button key={path} onClick={() => select(path)}>
              <Icon name={icon} />
              <span>
                {name}
                <small>{description}</small>
              </span>
              <Icon name="arrow" size={15} />
            </button>
          ))}
          {!results.length && <p>No matching features.</p>}
        </div>
      </dialog>
    </div>
  )
}
