import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import './index.css'
import './console/console.css'
import AccountGate from './components/AccountGate.jsx'
import App from './App.jsx'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <AccountGate><App /></AccountGate>
    </BrowserRouter>
  </StrictMode>,
)
