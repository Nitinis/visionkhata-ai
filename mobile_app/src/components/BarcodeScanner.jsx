import React, { useEffect, useRef, useState } from 'react'
import { BrowserMultiFormatReader } from '@zxing/browser'
import { Modal } from './ui.jsx'
import { api } from '../api.js'

/**
 * mode="barcode": live decode (native BarcodeDetector, ZXing fallback) -> onCode(code)
 * mode="counter": capture counter frame -> POST /api/vision/scan-product -> onProducts(matches)
 * Always offers manual code entry / demo scan as graceful fallbacks.
 */
export default function BarcodeScanner({ mode = 'barcode', onCode, onProducts, onClose, toast }) {
  const videoRef = useRef(null)
  const doneRef = useRef(false)
  const [err, setErr] = useState('')
  const [manual, setManual] = useState('')
  const [busy, setBusy] = useState(false)
  const [hint, setHint] = useState('Point at a barcode')

  const finish = (code) => {
    if (doneRef.current) return
    doneRef.current = true
    onCode?.(code)
    onClose()
  }

  useEffect(() => {
    let stream, timer, controls, stopped = false
    ;(async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' } }, audio: false })
        if (stopped) return stream.getTracks().forEach((t) => t.stop())
        const v = videoRef.current
        v.srcObject = stream
        await v.play()
        if (mode !== 'barcode') return
        if ('BarcodeDetector' in window) {
          const det = new window.BarcodeDetector({ formats: ['ean_13', 'ean_8', 'upc_a', 'upc_e', 'code_128', 'code_39', 'qr_code'] })
          timer = setInterval(async () => {
            try {
              const r = await det.detect(v)
              if (r.length) finish(r[0].rawValue)
            } catch { /* ignore frame errors */ }
          }, 200)
        } else {
          const reader = new BrowserMultiFormatReader()
          controls = await reader.decodeFromVideoElement(v, (res) => { if (res) finish(res.getText()) })
        }
      } catch (e) {
        setErr('Camera not available. Type the code below or use demo scan.')
      }
    })()
    return () => {
      stopped = true
      clearInterval(timer)
      try { controls?.stop() } catch { /* noop */ }
      stream?.getTracks().forEach((t) => t.stop())
    }
    // eslint-disable-next-line
  }, [])

  const captureFrame = () => {
    const v = videoRef.current
    if (!v || !v.videoWidth) return null
    const c = document.createElement('canvas')
    const s = Math.min(1, 800 / v.videoWidth)
    c.width = v.videoWidth * s; c.height = v.videoHeight * s
    c.getContext('2d').drawImage(v, 0, 0, c.width, c.height)
    return c.toDataURL('image/jpeg', 0.8)
  }

  const counterScan = async (demo = false) => {
    setBusy(true)
    try {
      const r = await api('/api/vision/scan-product', { method: 'POST', body: { frame: demo ? null : captureFrame(), demo } })
      setHint(r.message)
      if (r.found) { onProducts?.(r.matches, r); onClose() } else toast(r.message, 'warn')
    } catch (e) { toast(e.message, 'error') } finally { setBusy(false) }
  }

  return (
    <Modal title={mode === 'counter' ? 'Counter Scan' : 'Scan Barcode'} onClose={onClose}>
      {err ? <p className="text-amber-700 text-sm mb-2">{err}</p> : (
        <div className="relative rounded-2xl overflow-hidden bg-black aspect-video mb-2">
          <video ref={videoRef} playsInline muted className="w-full h-full object-cover" />
          <div className="absolute inset-x-8 top-1/2 h-0.5 bg-red-500/80 animate-pulse" />
        </div>
      )}
      <p className="text-sm text-slate-600 mb-2">{hint}</p>
      {mode === 'counter' && (
        <button disabled={busy} className="btn-primary w-full mb-2" onClick={() => counterScan(false)}>
          {busy ? 'Scanning…' : '📸 Capture & Scan'}
        </button>
      )}
      <div className="flex gap-2 mb-2">
        <input className="input" inputMode="numeric" placeholder="Type barcode" value={manual} onChange={(e) => setManual(e.target.value)} />
        <button className="btn-ghost" onClick={() => manual.trim() && (mode === 'counter'
          ? api('/api/vision/scan-product', { method: 'POST', body: { code: manual.trim() } })
              .then((r) => (r.found ? (onProducts(r.matches, r), onClose()) : toast(r.message, 'warn'))).catch((e) => toast(e.message, 'error'))
          : finish(manual.trim()))}>Go</button>
      </div>
      {mode === 'counter' && <button className="btn-ghost w-full" onClick={() => counterScan(true)}>Demo scan (no camera)</button>}
    </Modal>
  )
}
