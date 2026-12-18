import React from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.jsx'
import WebSpatialSupport from './WebSpatialSupport.jsx'
import './index.css'

createRoot(document.getElementById('root')).render(
  <WebSpatialSupport>
    <App />
  </WebSpatialSupport>,
)
