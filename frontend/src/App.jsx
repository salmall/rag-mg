// App.jsx — the whole chat screen: message list, input box, Send button.
// It keeps the conversation in the browser and sends ALL of it with each question,
// which is why the Flask server can stay stateless (it remembers nothing).

import { useEffect, useState } from 'react'
import './App.css'

export default function App() {
  // useState gives a component "memory". Each call returns [value, setter].
  // Calling the setter stores a new value AND makes React redraw the screen.
  const [messages, setMessages] = useState([]) // [{ role: 'user'|'assistant', content }]
  const [input, setInput] = useState('') // what is currently typed in the box
  const [thinking, setThinking] = useState(false) // true while waiting for the model
  const [error, setError] = useState('') // friendly error text, '' when all is fine
  const [modelInfo, setModelInfo] = useState('loading...') // shown in the footer

  // useEffect with [] runs once, after the first draw: ask the API which model is answering.
  useEffect(() => {
    fetch('/api/health')
      .then((response) => response.json())
      .then((data) => setModelInfo(`${data.provider} / ${data.model}`))
      .catch(() => setModelInfo('API not reachable'))
  }, [])

  async function sendMessage(event) {
    event.preventDefault() // stop the form from reloading the page
    const text = input.trim()
    if (!text || thinking) return

    // Show the user's bubble straight away, and clear the box.
    const history = messages // the conversation BEFORE this new message
    setMessages([...history, { role: 'user', content: text }])
    setInput('')
    setError('')
    setThinking(true)

    try {
      // POST the new message plus the full history as JSON.
      // '/api/chat' is a relative URL: same server that served this page.
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text, history }),
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`)

      // Add the bot's bubble. We use the "function" form of the setter so we
      // build on the latest list, which already contains the user's message.
      setMessages((current) => [...current, { role: 'assistant', content: data.reply }])
    } catch (err) {
      setError(`Sorry, the chatbot is unavailable right now. (${err.message})`)
    } finally {
      setThinking(false) // runs on success AND on error
    }
  }

  return (
    <div className="app">
      <header>My First Deployed Chatbot</header>

      <main className="messages">
        {messages.length === 0 && (
          <p className="hint">Ask me anything, e.g. "My MG ZS says Low Oil Pressure, what do I do?"</p>
        )}
        {messages.map((message, index) => (
          <div key={index} className={`bubble ${message.role}`}>
            {message.content}
          </div>
        ))}
        {thinking && <div className="bubble assistant thinking">thinking...</div>}
        {error && <div className="error">{error}</div>}
      </main>

      <form className="composer" onSubmit={sendMessage}>
        <input
          value={input}
          onChange={(event) => setInput(event.target.value)}
          placeholder="Type a message..."
          autoFocus
        />
        <button type="submit" disabled={thinking || !input.trim()}>
          Send
        </button>
      </form>

      <footer>Answering model: {modelInfo}</footer>
    </div>
  )
}
