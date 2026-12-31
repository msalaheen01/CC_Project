import { useEffect, useState } from 'react'

export default function App() {
  const [message, setMessage] = useState('Checking connection...')

  useEffect(() => {
    const controller = new AbortController()
    async function check() {
      try {
        const response = await fetch('/api/health/', { signal: controller.signal })
        if (!response.ok || (await response.json()).status !== 'ok') {
          throw new Error('Health check failed')
        }
        setMessage('Connected to Django and SQLite')
      } catch {
        if (!controller.signal.aborted) {
          setMessage('Connection failed. Check the Django server and reload.')
        }
      }
    }
    void check()
    return () => controller.abort()
  }, [])

  return (
    <main>
      <small>CLAUDE CORPS / 2027</small>
      <h1>Constituent Services</h1>
      <p role="status">{message}</p>
    </main>
  )
}
