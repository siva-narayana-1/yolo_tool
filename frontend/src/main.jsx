import { StrictMode, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import axios from 'axios'
import './index.css'
import App from './App.jsx'
import LoginPage from './pages/LoginPage.jsx'
import Toaster, { notify } from './components/Toaster.jsx'

const API_URL = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000') + '/api'

function setAuthHeader(token) {
  if (token) axios.defaults.headers.common['Authorization'] = `Bearer ${token}`
  else delete axios.defaults.headers.common['Authorization']
}

function clearStoredSession() {
  localStorage.removeItem('sessionToken')
  localStorage.removeItem('userId')
  localStorage.removeItem('username')
}

function Root() {
  const [user, setUser] = useState(null)
  const [checking, setChecking] = useState(true)

  useEffect(() => {
    const token = localStorage.getItem('sessionToken')
    if (!token) {
      setChecking(false)
      return
    }
    setAuthHeader(token)
    axios.get(`${API_URL}/auth/verify`)
      .then(res => setUser({ token, userId: res.data.user_id, username: res.data.username }))
      .catch(() => {
        clearStoredSession()
        setAuthHeader(null)
      })
      .finally(() => setChecking(false))
  }, [])

  const handleLogin = (u) => {
    setAuthHeader(u.token)
    setUser(u)
    notify.success(`Welcome, ${u.username}`)
  }

  const handleLogout = async () => {
    try {
      await axios.post(`${API_URL}/auth/logout`)
    } catch {
      // Session may already be invalid server-side; log out locally regardless.
    }
    clearStoredSession()
    setAuthHeader(null)
    setUser(null)
    notify.info('You have been signed out')
  }

  if (checking) return null
  return (
    <>
      {user ? <App user={user} onLogout={handleLogout} /> : <LoginPage onLogin={handleLogin} />}
      <Toaster />
    </>
  )
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <Root />
  </StrictMode>,
)
