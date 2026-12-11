import { Routes, Route, Link, Navigate } from 'react-router-dom'
import Shell from './console/Shell'
import Overview from './console/Overview'
import { Integrations, ProfileSettings, Reports, Shortlist } from './console/FeaturePages'
import ProfilePage from './pages/ProfilePage.jsx'
import WeeklyPlanPage from './pages/WeeklyPlanPage.jsx'
import ApplicationsPage from './pages/ApplicationsPage.jsx'
import PrepGuidePage from './pages/PrepGuidePage.jsx'
import ResumeLibraryPage from './pages/ResumeLibraryPage.jsx'

import { useAccount } from './utils/account.js'
import QuestionBank from './pages/QuestionBank'
import StudyPage from './pages/StudyPage.jsx'
import WorkspacePage from './pages/WorkspacePage.jsx'
function NotFound() {
  return (
    <div className="panel panel--center">
      <p className="panel__eyebrow">404</p>
      <h1 className="panel__title">This page isn't part of the flow yet</h1>
      <p className="panel__desc">The route you followed doesn't exist — yet.</p>
      <div className="form__actions">
        <Link to="/profile" className="btn btn--primary">
          Back to profile setup
        </Link>
      </div>
    </div>
  )
}

function PrepGuideIndex() {
  return (
    <section className="page">
      <header className="page__header">
        <h1 className="page__title">Prep Guide</h1>
        <p className="page__desc">Open an application to view its interview prep guide.</p>
      </header>
      <Link to="/applications" className="btn btn--primary">
        View applications
      </Link>
    </section>
  )
}

function App() {
  const account = useAccount()
  return (
    <Shell>
      <Routes>
        <Route path="/" element={<Overview />} />
        <Route path="/study" element={<StudyPage />} />
        <Route path="/question-bank" element={<QuestionBank />} />
        <Route path="/profile" element={<ProfileSettings />} />
        <Route
          path="/profile/new"
          element={account.user ? <Navigate to="/profile" replace /> : <ProfilePage key="new" />}
        />
        <Route path="/integrations" element={<Integrations />} />
        <Route path="/reports" element={<Reports />} />
        <Route path="/shortlist" element={<Shortlist />} />
        <Route path="/inbox" element={<WorkspacePage inboxOnly />} />
        <Route path="/weekly-plan" element={<WeeklyPlanPage />} />
        <Route path="/applications" element={<ApplicationsPage />} />
        <Route path="/prep-guide" element={<PrepGuideIndex />} />
        <Route path="/prep-guide/:id" element={<PrepGuidePage />} />
        <Route path="/workspace" element={<WorkspacePage />} />
        <Route path="/resumes" element={<ResumeLibraryPage />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Shell>
  )
}

export default App
