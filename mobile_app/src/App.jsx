import React, { useCallback, useState } from 'react'
import { api, inr } from './api.js'
import { Toasts } from './components/ui.jsx'
import CustomerPanel from './components/CustomerPanel.jsx'
import ProductPanel, { ProductForm } from './components/ProductPanel.jsx'
import { Cart, CheckoutBar } from './components/CartCheckout.jsx'
import { LedgerDrawer, RegisterModal } from './components/Modals.jsx'
import BarcodeScanner from './components/BarcodeScanner.jsx'

export default function App() {
  const [toasts, setToasts] = useState([])
  const [active, setActive] = useState(null) // {customer, family}
  const [cart, setCart] = useState([])
  const [reg, setReg] = useState(null)
  const [families, setFamilies] = useState([])
  const [ledger, setLedger] = useState(null)
  const [scanner, setScanner] = useState(null) // 'barcode' | 'counter'
  const [form, setForm] = useState(null) // {local, code}
  const [reloadKey, setReloadKey] = useState(0)

  const toast = useCallback((msg, type = 'ok') => {
    const id = Math.random()
    setToasts((t) => [...t, { id, msg, type }])
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 3200)
  }, [])

  const addToCart = (p, n = 1) => setCart((c) => {
    const ex = c.find((l) => l.product.id === p.id)
    return ex ? c.map((l) => (l.product.id === p.id ? { ...l, qty: l.qty + n } : l)) : [...c, { product: p, qty: n }]
  })
  const setQty = (id, q) => setCart((c) => (q <= 0 ? c.filter((l) => l.product.id !== id) : c.map((l) => (l.product.id === id ? { ...l, qty: q } : l))))
  const remove = (id) => setCart((c) => c.filter((l) => l.product.id !== id))
  const total = Math.round(cart.reduce((s, l) => s + l.product.price * l.qty, 0) * 100) / 100

  const onBarcode = async (code) => {
    try {
      const p = await api(`/api/products/barcode/${encodeURIComponent(code)}`)
      addToCart(p); toast(`Added ${p.name}`)
    } catch (e) {
      toast(`${e.message} Add it now?`, 'warn')
      setForm({ local: false, code })
    }
  }

  const openRegister = async (face) => {
    try { setFamilies(await api('/api/families')) } catch (e) { toast(e.message, 'error') }
    setReg(face)
  }

  const resetDemo = async () => {
    try { await api('/api/demo/reset', { method: 'POST' }); setCart([]); setActive(null); setReloadKey((k) => k + 1); toast('Demo data reset.') }
    catch (e) { toast(e.message, 'error') }
  }

  const onPaid = (r) => {
    setCart([]); setActive(null); setReloadKey((k) => k + 1)
    toast(`Bill #${r.bill_id} paid · ${inr(r.total_amount)}`)
  }

  return (
    <div className="min-h-screen pb-52">
      <Toasts items={toasts} />
      <header className="bg-emerald-700 text-white px-4 py-3 flex items-center justify-between sticky top-0 z-30">
        <div className="font-extrabold text-lg">VisionKhata AI</div>
        <div className="flex items-center gap-2 text-sm">
          {active && <span className="bg-white/20 rounded-full px-3 py-1">{active.customer.name} · {inr(active.family.total_udhaar)}</span>}
          <button className="underline" onClick={resetDemo}>Reset demo</button>
        </div>
      </header>

      <main className="max-w-6xl mx-auto p-3 grid gap-3 lg:grid-cols-2">
        <CustomerPanel active={active} refreshKey={reloadKey} toast={toast}
          onSelect={setActive} onRegister={openRegister} onLedger={setLedger} />
        <div className="space-y-3">
          <ProductPanel toast={toast} reloadKey={reloadKey} onAdd={(p) => addToCart(p)}
            onBarcode={() => setScanner('barcode')} onCounter={() => setScanner('counter')}
            onNewProduct={() => setForm({ local: false, code: '' })} onNewLocal={() => setForm({ local: true, code: '' })} />
          <Cart cart={cart} setQty={setQty} remove={remove} total={total} />
        </div>
      </main>

      <CheckoutBar cart={cart} total={total} active={active} toast={toast} onPaid={onPaid} />

      {scanner && <BarcodeScanner mode={scanner} toast={toast} onClose={() => setScanner(null)}
        onCode={onBarcode} onProducts={(ms) => { ms.forEach((p) => addToCart(p)); toast(`Added ${ms[0].name}`) }} />}
      {form && <ProductForm local={form.local} initialCode={form.code} toast={toast} onClose={() => setForm(null)}
        onCreated={(p) => { addToCart(p); setForm(null); setReloadKey((k) => k + 1) }} />}
      {reg && <RegisterModal face={reg} families={families} toast={toast} onClose={() => setReg(null)}
        onDone={(a) => { setActive(a); setReg(null) }} />}
      {ledger && <LedgerDrawer familyId={ledger} toast={toast} onClose={() => setLedger(null)}
        onChanged={(fam) => { setActive((a) => (a && a.family.id === fam.id ? { ...a, family: fam } : a)); setReloadKey((k) => k + 1) }} />}
    </div>
  )
}
