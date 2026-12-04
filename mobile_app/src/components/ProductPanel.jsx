import React, { useEffect, useState } from 'react'
import { api, inr } from '../api.js'
import { Field, Modal } from './ui.jsx'
import BarcodeScanner from './BarcodeScanner.jsx'

export function ProductForm({ local, initialCode = '', onClose, onCreated, toast }) {
  const [f, setF] = useState({ label_or_barcode: initialCode, name: '', category: local ? 'Loose' : 'General', price: '', stock: '100' })
  const [scan, setScan] = useState(false)
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  const save = async () => {
    if (!f.name.trim()) return toast('Enter item name.', 'warn')
    if (!(Number(f.price) > 0)) return toast('Enter a price above 0.', 'warn')
    if (!local && !f.label_or_barcode.trim()) return toast('Scan or type the barcode.', 'warn')
    setBusy(true)
    try {
      const body = { name: f.name, category: f.category, price: Number(f.price), stock: Number(f.stock) || 0 }
      if (!local) body.label_or_barcode = f.label_or_barcode.trim()
      const p = await api(local ? '/api/products/local' : '/api/products', { method: 'POST', body })
      toast(`${p.name} added.`); onCreated(p)
    } catch (e) { toast(e.message, 'error') } finally { setBusy(false) }
  }

  return (
    <Modal title={local ? 'Add Local Item (No Barcode)' : 'Add Product (Barcode)'} onClose={onClose}>
      {!local && (
        <Field label="Barcode">
          <div className="flex gap-2">
            <input className="input" inputMode="numeric" value={f.label_or_barcode} onChange={set('label_or_barcode')} />
            <button className="btn-ghost" onClick={() => setScan(true)}>📷 Scan</button>
          </div>
        </Field>
      )}
      <Field label="Name"><input className="input" value={f.name} onChange={set('name')} /></Field>
      <Field label="Category"><input className="input" value={f.category} onChange={set('category')} /></Field>
      <div className="flex gap-2">
        <Field label="Price (₹)"><input className="input" inputMode="decimal" value={f.price} onChange={set('price')} /></Field>
        <Field label="Stock"><input className="input" inputMode="decimal" value={f.stock} onChange={set('stock')} /></Field>
      </div>
      <button disabled={busy} className="btn-primary w-full" onClick={save}>{busy ? 'Saving…' : 'Save item'}</button>
      {scan && <BarcodeScanner mode="barcode" toast={toast} onClose={() => setScan(false)}
        onCode={async (code) => {
          setF((s) => ({ ...s, label_or_barcode: code }))
          try {
            const p = await api(`/api/products/barcode/${encodeURIComponent(code)}`)
            toast(`Barcode already used by ${p.name}.`, 'warn')
          } catch { toast('Barcode captured.') }
        }} />}
    </Modal>
  )
}

export default function ProductPanel({ onAdd, onBarcode, onCounter, onNewProduct, onNewLocal, reloadKey, toast }) {
  const [q, setQ] = useState('')
  const [products, setProducts] = useState([])

  useEffect(() => {
    const t = setTimeout(() => {
      api('/api/products' + (q ? `?q=${encodeURIComponent(q)}` : '')).then(setProducts).catch((e) => toast(e.message, 'error'))
    }, 150)
    return () => clearTimeout(t)
  }, [q, reloadKey]) // eslint-disable-line

  return (
    <section className="card">
      <div className="grid grid-cols-2 gap-2 mb-2">
        <button className="btn-primary" onClick={onBarcode}>📷 Scan Barcode</button>
        <button className="btn-primary bg-indigo-600" onClick={onCounter}>🛒 Counter Scan</button>
        <button className="btn-ghost text-sm" onClick={onNewProduct}>+ Add Product (Barcode)</button>
        <button className="btn-ghost text-sm" onClick={onNewLocal}>+ Add Local Item (No Barcode)</button>
      </div>
      <input className="input mb-2" placeholder="Search products or barcode…" value={q} onChange={(e) => setQ(e.target.value)} />
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 max-h-72 overflow-y-auto">
        {products.map((p) => (
          <button key={p.id} onClick={() => onAdd(p)} disabled={p.stock <= 0}
            className="text-left rounded-xl border border-slate-200 p-2 active:scale-95 transition disabled:opacity-40 bg-white">
            <div className="text-sm font-semibold leading-tight line-clamp-2">{p.name}</div>
            <div className="flex justify-between items-center mt-1">
              <span className="font-bold text-emerald-700">{inr(p.price)}</span>
              {p.is_local && <span className="text-[10px] bg-amber-100 text-amber-800 rounded px-1">LOOSE</span>}
            </div>
          </button>
        ))}
        {products.length === 0 && <p className="col-span-full text-sm text-slate-500">No products match.</p>}
      </div>
    </section>
  )
}
