import React, { useCallback, useEffect, useRef, useState } from 'react'
import { api, inr } from '../api.js'

const SOURCES = [
  ['security_cam', 'Security Cam'],
  ['shirt_cam', 'Shirt Cam'],
  ['default_cam', 'Default Cam'],
]
const INTERVAL_MS = 165 // ~6 FPS
const DEMO_SETS = ['rajesh,sunita', 'mohan,kavita,aman', 'rajesh,stranger', 'sunita,stranger,aman']

export default function CustomerPanel({ active, onSelect, onRegister, onLedger, toast, refreshKey }) {
  const videoRef = useRef(null)
  const streamRef = useRef(null)
  const inFlight = useRef(false)
  const emptyCount = useRef(0)
  const fileFrame = useRef(null)
  const demoRef = useRef(null)
  const serverFeed = useRef(false)

  const [source, setSource] = useState('default_cam')
  const [used, setUsed] = useState('default_cam')
  const [camOk, setCamOk] = useState(false)
  const [faces, setFaces] = useState([])
  const [fps, setFps] = useState(0)
  const [demoOn, setDemoOn] = useState(false)
  const [serverCams, setServerCams] = useState({})
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [serverMsg, setServerMsg] = useState('')
  const [ms, setMs] = useState(0)
  const lastErr = useRef('')

  useEffect(() => { api('/api/vision/cameras').then((r) => setServerCams(r.sources)).catch(() => {}) }, [])

  // Open camera for selected source, with automatic fallback to default webcam.
  const openCamera = useCallback(async (src) => {
    streamRef.current?.getTracks().forEach((t) => t.stop())
    streamRef.current = null
    serverFeed.current = false
    setCamOk(false)
    let want = src
    let note = ''
    if (src !== 'default_cam' && serverCams[src]) {
      serverFeed.current = true // backend grabs frames from RTSP / configured URL
      setUsed(src); setMsg(`${src.replace('_', ' ')}: server feed`); return
    }
    try {
      let constraints = { video: { width: { ideal: 640 } }, audio: false }
      if (src === 'shirt_cam') {
        const devs = (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === 'videoinput')
        if (devs.length > 1) constraints = { video: { deviceId: { exact: devs[devs.length - 1].deviceId } }, audio: false }
        else { want = 'default_cam'; note = 'Shirt cam not attached, using default cam.' }
      } else if (src === 'security_cam') { want = 'default_cam'; note = 'Security cam not configured, using default cam.' }
      const s = await navigator.mediaDevices.getUserMedia(constraints)
      streamRef.current = s
      if (videoRef.current) { videoRef.current.srcObject = s; await videoRef.current.play().catch(() => {}) }
      setCamOk(true); setUsed(want); setMsg(note)
      if (note) toast(note, 'warn')
    } catch {
      setUsed('default_cam'); setMsg('No camera. Use Demo or Upload photo.')
      toast('Camera unavailable. Use Demo faces or upload a photo.', 'warn')
    }
  }, [serverCams, toast])

  useEffect(() => { openCamera(source); return () => streamRef.current?.getTracks().forEach((t) => t.stop()) }, [source, serverCams]) // eslint-disable-line

  // Detection loop: one request at a time, ~165ms cadence, never piles up.
  useEffect(() => {
    let alive = true, timer, last = performance.now(), frames = 0, demoIdx = 0
    const canvas = document.createElement('canvas')
    const tick = async () => {
      if (!alive) return
      const t0 = performance.now()
      if (!inFlight.current && !document.hidden) {
        let body = { camera_source: source }
        if (demoOn) body.demo = DEMO_SETS[demoIdx = demoRef.current ?? 0]
        else if (fileFrame.current) body.frame = fileFrame.current
        else if (camOk && videoRef.current?.videoWidth) {
          const v = videoRef.current
          const sc = Math.min(1, 480 / v.videoWidth) // smaller frame = faster server work
          canvas.width = v.videoWidth * sc; canvas.height = v.videoHeight * sc
          canvas.getContext('2d').drawImage(v, 0, 0, canvas.width, canvas.height)
          body.frame = canvas.toDataURL('image/jpeg', 0.7)
        } else if (!serverFeed.current) body = null
        if (body) {
          inFlight.current = true
          const ts = performance.now()
          try {
            const r = await api('/api/face/identify', { method: 'POST', body })
            if (!alive) return
            setMs(Math.round(performance.now() - ts)); setErr(''); lastErr.current = ''; setServerMsg(r.message || '')
            if (r.faces.length) { emptyCount.current = 0; setFaces(r.faces) }
            else if (++emptyCount.current > 4) setFaces([])
            if (r.camera_source_used) setUsed(r.camera_source_used)
            frames++
          } catch (e) {
            const m = e?.message === 'Failed to fetch' ? 'Cannot reach server (network/CORS): ' + e.message : (e?.message || String(e))
            if (alive) { setErr(m); if (lastErr.current !== m) { lastErr.current = m; toast('Face API error: ' + m, 'error') } }
          } finally { inFlight.current = false }
        }
      }
      const now = performance.now()
      if (now - last > 1000) { setFps(Math.round((frames * 1000) / (now - last))); frames = 0; last = now }
      timer = setTimeout(tick, Math.max(0, INTERVAL_MS - (performance.now() - t0)))
    }
    tick()
    return () => { alive = false; clearTimeout(timer) }
  }, [source, camOk, demoOn, refreshKey])

  // keep active family udhaar fresh after checkout/settlement
  useEffect(() => { setFaces((f) => f.slice()) }, [refreshKey])

  const upload = (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    const rd = new FileReader()
    rd.onload = () => { fileFrame.current = rd.result; setDemoOn(false); toast('Photo loaded. Detecting…') }
    rd.readAsDataURL(file)
  }

  const clearManual = () => { fileFrame.current = null; setDemoOn(false); setFaces([]) }

  return (
    <section className="card">
      <div className="flex gap-1 mb-2">
        {SOURCES.map(([k, label]) => (
          <button key={k} onClick={() => setSource(k)}
            className={`flex-1 rounded-xl py-2 text-sm font-semibold border ${source === k ? 'bg-slate-900 text-white border-slate-900' : 'bg-white border-slate-300'}`}>
            {label}
          </button>
        ))}
      </div>
      <div className="relative rounded-xl overflow-hidden bg-slate-900 aspect-video">
        <video ref={videoRef} playsInline muted className="w-full h-full object-cover" />
        {!camOk && <div className="absolute inset-0 flex items-center justify-center text-slate-300 text-sm p-4 text-center">{serverFeed.current ? 'Server feed active' : 'No live camera'}</div>}
        <span className="absolute top-2 left-2 text-xs bg-black/60 text-white rounded-full px-2 py-1">
          {used.replace('_', ' ')}{used !== source ? ' (fallback)' : ''} · {fps} fps
        </span>
      </div>
      {msg && <p className="text-xs text-amber-700 mt-1">{msg}</p>}
      {err && <p className="text-xs text-red-600 font-semibold mt-1">Face API error: {err}</p>}
      {!err && ms > 0 && <p className="text-xs text-slate-400 mt-1">identify {ms} ms</p>}
      <div className="flex gap-2 mt-2 text-sm">
        <button className={demoOn ? 'btn-primary flex-1 py-2' : 'btn-ghost flex-1 py-2'}
          onClick={() => { fileFrame.current = null; demoRef.current = Math.floor(Math.random() * DEMO_SETS.length); setDemoOn((d) => !d) }}>
          {demoOn ? 'Demo faces ON' : 'Demo faces'}
        </button>
        <label className="btn-ghost flex-1 py-2 text-center cursor-pointer">
          Upload photo<input type="file" accept="image/*" hidden onChange={upload} />
        </label>
        {(demoOn || fileFrame.current) && <button className="btn-ghost py-2" onClick={clearManual}>Clear</button>}
      </div>

      <div className="mt-3 space-y-2">
        {faces.length === 0 && <p className="text-sm text-slate-500">{serverMsg.startsWith('No face') || serverMsg.startsWith('No readable') ? serverMsg : 'No customer in view.'}</p>}
        {faces.map((f, i) => {
          const isActive = f.customer && active?.customer?.id === f.customer.id
          return f.status === 'matched' ? (
            <div key={f.customer.id + '-' + i} onClick={() => onSelect({ customer: f.customer, family: f.family })}
              className={`rounded-xl border-2 p-3 cursor-pointer ${isActive ? 'border-emerald-600 bg-emerald-50' : 'border-slate-200'}`}>
              <div className="flex justify-between items-start">
                <div>
                  <div className="font-bold">{f.customer.name} <span className="text-xs font-normal text-slate-500">({f.customer.relation})</span></div>
                  <div className="text-sm text-slate-600">{f.family.family_name}</div>
                </div>
                <span className="text-xs rounded-full bg-emerald-100 text-emerald-800 px-2 py-1">✓ {Math.round(f.confidence * 100)}%</span>
              </div>
              <div className="flex justify-between items-center mt-1">
                <span className={`font-bold ${f.family.total_udhaar > 0 ? 'text-red-600' : 'text-emerald-700'}`}>Udhaar {inr(f.family.total_udhaar)}</span>
                <button className="text-sm underline" onClick={(e) => { e.stopPropagation(); onLedger(f.family.id) }}>Khata</button>
              </div>
              {isActive && <div className="text-xs text-emerald-700 font-semibold mt-1">Active for billing</div>}
            </div>
          ) : (
            <div key={'u' + i} className="rounded-xl border-2 border-dashed border-amber-400 bg-amber-50 p-3 flex justify-between items-center">
              <div><div className="font-bold">Unknown person</div><div className="text-xs text-slate-600">Not in any family yet</div></div>
              <button className="btn-primary py-2 text-sm" onClick={() => onRegister(f)}>Register</button>
            </div>
          )
        })}
      </div>
    </section>
  )
}
