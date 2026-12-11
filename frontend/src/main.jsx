// main.jsx — the JavaScript entry point. It finds <div id="root"> in index.html
// and tells React to draw our <App /> component inside it.

import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.jsx'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
