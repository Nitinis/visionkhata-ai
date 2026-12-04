import React, { useMemo, useState } from 'react'
import { QRCodeSVG } from 'qrcode.react'
import { api, inr } from '../api.js'
import { Modal } from './ui.jsx'

const UPI_ID = import.meta.env.VITE_UPI_ID || 'kirana@upi'
const r2 = (n) => Math.round((n + Number.EPSILON) * 100) / 100

export function Cart({ cart, setQty, remove, total }) {
  return (
    <section className="card">
      <h2 className="font-bold mb-2">Bill ({cart.length})</h2>
      {cart.length === 0 && <p className="text-sm text-slate-500">Scan or tap a product to start.</p>}
      <ul className="divide-y">
        {cart.map(({ product: p, qty }) => (
          <li key={p.id} className="py-2 flex items-center gap-2">
            <div className="flex-1 min-w-0">
              <div className="text-sm font-semibold truncate">{p.name}</div>
              <div className="text-xs text-slate-500">{inr(p.price)} × {qty}</div>
            </div>
            <button className="w-10 h-10 rounded-full border text-xl" onClick={() => setQty(p.id, qty - 1)}>−</button>
            <span className="w-8 text-center font-bold">{qty}</span>
            <button className="w-10 h-10 rounded-full border text-xl" onClick={() => setQty(p.id, qty + 1)}>+</button>
            <span className="w-16 text-right font-semibold">{inr(r2(p.price * qty))}</span>
            <button className="text-red-500 text-xl px-1" onClick={() => remove(p.id)} aria-label="Remove">🗑</button>
          </li>
        ))}
      </ul>
      <div className="flex justify-between text-xl font-extrabold mt-2 pt-2 border-t"><span>Total</span><span>{inr(total)}</span></div>
    </section>
  )
}

export function CheckoutBar({ cart, total, active, toast, onPaid }) {
  const [mode, setMode] = useState('CASH')
  const [cash, setCash] = useState('')
  const [upi, setUpi] = useState('')
  const [udh, setUdh] = useState('')
  const [showUpi, setShowUpi] = useState(false)
  const [receipt, setReceipt] = useState(null)
  const [busy, setBusy] = useState(false)

  const split = useMemo(() => ({ cash: Number(cash) || 0, upi: Number(upi) || 0, udh: Number(udh) || 0 }), [cash, upi, udh])
  const remaining = r2(total - split.cash - split.upi - split.udh)
  const needsFamily = mode === 'UDHAAR' || (mode === 'SPLIT' && split.udh > 0)
  const fam = active?.family
  const valid = cart.length > 0 && total > 0 && (mode !== 'SPLIT' || Math.abs(remaining) < 0.01) && (!needsFamily || fam)

  const autoBalance = () => {
    // put the leftover into udhaar when a family is active, otherwise into cash
    if (fam) setUdh(String(Math.max(0, r2(total - split.cash - split.upi))))
    else setCash(String(Math.max(0, r2(total - split.upi - split.udh))))
  }

  const pay = async () => {
    setBusy(true)
    try {
      const body = {
        items: cart.map((c) => ({ product_id: c.product.id, quantity: c.qty })),
        customer_id: active?.customer?.id ?? null, family_id: fam?.id ?? null, payment_mode: mode,
        ...(mode === 'SPLIT' ? { cash_paid: split.cash, upi_paid: split.upi, udhaar_added: split.udh } : {}),
      }
      const r = await api('/api/checkout', { method: 'POST', body })
      setReceipt({ ...r, customer: active?.customer })
      setCash(''); setUpi(''); setUdh(''); setShowUpi(false)
      onPaid(r)
    } catch (e) { toast(e.message, 'error') } finally { setBusy(false) }
  }

  const upiAmount = mode === 'SPLIT' ? split.upi : total
  const onPay = () => ((mode === 'UPI' || (mode === 'SPLIT' && split.upi > 0)) ? setShowUpi(true) : pay())

  return (
    <>
      <div className="fixed bottom-0 inset-x-0 z-40 bg-white border-t shadow-2xl p-3 pb-5">
        <div className="max-w-3xl mx-auto">
          <div className="grid grid-cols-4 gap-1 mb-2">
            {['CASH', 'UPI', 'UDHAAR', 'SPLIT'].map((m) => (
              <button key={m} onClick={() => setMode(m)}
                className={`rounded-xl py-2 text-sm font-bold border ${mode === m ? 'bg-slate-900 text-white border-slate-900' : 'bg-white'}`}>{m}</button>
            ))}
          </div>
          {mode === 'SPLIT' && (
            <div className="mb-2">
              <div className="grid grid-cols-3 gap-1">
                {[['Cash', cash, setCash], ['UPI', upi, setUpi], ['Udhaar', udh, setUdh]].map(([l, v, s]) => (
                  <input key={l} className="input !py-2" inputMode="decimal" placeholder={l} value={v} onChange={(e) => s(e.target.value)} />
                ))}
              </div>
              <div className="flex justify-between items-center text-sm mt-1">
                <span className={Math.abs(remaining) < 0.01 ? 'text-emerald-700' : 'text-red-600'}>
                  {Math.abs(remaining) < 0.01 ? 'Balanced ✓' : remaining > 0 ? `Remaining ${inr(remaining)}` : `Over by ${inr(-remaining)}`}
                </span>
                <button className="underline font-semibold" onClick={autoBalance}>Auto-balance</button>
              </div>
            </div>
          )}
          {needsFamily && !fam && <p className="text-xs text-red-600 mb-1">Udhaar needs a customer. Tap a customer card or register one.</p>}
          {needsFamily && fam && <p className="text-xs text-slate-600 mb-1">Adds to {fam.family_name} khata (now {inr(fam.total_udhaar)}).</p>}
          <button disabled={!valid || busy} onClick={onPay} className="btn-primary w-full text-lg disabled:opacity-40">
            {busy ? 'Processing…' : `Pay ${inr(total)} · ${mode}`}
          </button>
        </div>
      </div>

      {showUpi && (
        <Modal title={`Scan to pay ${inr(upiAmount)}`} onClose={() => setShowUpi(false)}>
          <div className="flex justify-center my-3">
            <QRCodeSVG size={200} value={`upi://pay?pa=${UPI_ID}&pn=Kirana&am=${upiAmount.toFixed(2)}&cu=INR`} />
          </div>
          <p className="text-center text-sm text-slate-600 mb-3">{UPI_ID} · exact amount {inr(upiAmount)}</p>
          <button className="btn-primary w-full" disabled={busy} onClick={pay}>Payment received ✓</button>
        </Modal>
      )}

      {receipt && (
        <Modal title={`Receipt #${receipt.bill_id}`} onClose={() => setReceipt(null)}>
          <ul className="text-sm divide-y mb-2">
            {receipt.items.map((i, k) => <li key={k} className="py-1 flex justify-between"><span>{i.name} × {i.quantity}</span><span>{inr(i.subtotal)}</span></li>)}
          </ul>
          <div className="flex justify-between font-extrabold text-lg"><span>Total</span><span>{inr(receipt.total_amount)}</span></div>
          <div className="text-sm text-slate-600 mt-1">
            {receipt.cash_paid > 0 && <div>Cash {inr(receipt.cash_paid)}</div>}
            {receipt.upi_paid > 0 && <div>UPI {inr(receipt.upi_paid)}</div>}
            {receipt.udhaar_added > 0 && <div>Udhaar added {inr(receipt.udhaar_added)}</div>}
          </div>
          {receipt.family && (
            <div className="mt-3 rounded-xl bg-amber-50 border border-amber-300 p-3 text-center">
              <div className="text-xs text-slate-600">{receipt.family.family_name} · Family Total Udhaar</div>
              <div className="text-2xl font-extrabold text-red-600">{inr(receipt.family.total_udhaar)}</div>
            </div>
          )}
          <button className="btn-primary w-full mt-3" onClick={() => setReceipt(null)}>Next customer</button>
        </Modal>
      )}
    </>
  )
}
