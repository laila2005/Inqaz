import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App.tsx'
import './index.css'
import { AuthProvider } from './context/AuthContext'
import { IncidentProvider } from './context/IncidentContext'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <AuthProvider>
      <IncidentProvider>
        <App />
      </IncidentProvider>
    </AuthProvider>
  </React.StrictMode>,
)
