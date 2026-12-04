import React, { useEffect, useState } from 'react'
import { api, inr } from '../api.js'
import { Field, Modal } from './ui.jsx'

export function RegisterModal({ face, families, onClose, onDone, toast }) {
  const [name, setName] = useState('')
  const [relation, setRelation] = useState('Father')
  const [familyId, setFamilyId] = useState('new')
  const [familyName, setFamilyName] = useState('')
  const [phone, setPhone] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async () => {
    if (!name.trim()) return toast('Enter a name.', 'warn')
    if (familyId === 'new' && !familyName.trim()) return toast('Enter a family name.', 'warn')
    setBusy(true)
    try {
      const body = { name, relation, phone: phone || null, face_token: face.face_token }
      if (familyId === 'new') body.family_name = familyName
      else body.family_id = Number(familyId)
      const r = await api('/api/face/register', { method: 'POST', body })
      toast(r.message)
      onDone({ customer: r.customer, family: r.family })
    } catch (e) { toast(e.message, 'error') } finally { setBusy(false) }
  }

  return (
    <Modal title="Register customer" onClose={onClose}>
      <Field label="Name"><input className="input" value={name} onChange={(e) => setName(e.target.value)} autoFocus /></Field>
      <Field label="Relation">
        <select className="input" value={relation} onChange={(e) => setRelation(e.target.value)}>
          {['Father', 'Mother', 'Son', 'Self'].map((r) => <option key={r}>{r}</option>)}
        </select>
      </Field>
      <Field label="Family">
        <select className="input" value={familyId} onChange={(e) => setFamilyId(e.target.value)}>
          <option value="new">+ New family</option>
          {families.map((f) => <option key={f.id} value={f.id}>{f.family_name}</option>)}
        </select>
      </Field>
      {familyId === 'new' && (
        <>
          <Field label="New family name"><input className="input" value={familyName} onChange={(e) => setFamilyName(e.target.value)} placeholder="e.g. Gupta Family" /></Field>
          <Field label="Phone (optional)"><input className="input" inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)} /></Field>
        </>
      )}
      <button disabled={busy} className="btn-primary w-full" onClick={submit}>{busy ? 'Saving…' : 'Save & use for billing'}</button>
    </Modal>
  )
}

export function LedgerDrawer({ familyId, onClose, onChanged, toast }) {
  const [data, setData] = useState(null)
  const [amount, setAmount] = useState('')
  const [mode, setMode] = useState('CASH')

  const load = () => api(`/api/families/${familyId}/ledger`).then(setData).catch((e) => toast(e.message, 'error'))
  useEffect(() => { load() }, [familyId]) // eslint-disable-line

  const settle = async (full) => {
    try {
      const r = await api(`/api/families/${familyId}/settle-udhaar`, {
        method: 'POST', body: { amount: full ? null : Number(amount), mode } })
      toast(r.message); setAmount(''); await load(); onChanged(r.family)
    } catch (e) { toast(e.message, 'error') }
  }

  return (
    <Modal title={data ? `${data.family.family_name} · Khata` : 'Khata'} onClose={onClose} side>
      {!data ? <p>Loading…</p> : (
        <>
          <div className="text-center my-2">
            <div className="text-sm text-slate-500">Total Udhaar</div>
            <div className={`text-4xl font-extrabold ${data.family.total_udhaar > 0 ? 'text-red-600' : 'text-emerald-700'}`}>{inr(data.family.total_udhaar)}</div>
            <div className="text-xs text-slate-500 mt-1">{data.members.map((m) => `${m.name} (${m.relation})`).join(' · ')}</div>
          </div>
          {data.family.total_udhaar > 0 && (
            <div className="card mb-3">
              <div className="flex gap-2 mb-2">
                {['CASH', 'UPI'].map((m) => (
                  <button key={m} onClick={() => setMode(m)} className={`flex-1 rounded-xl py-2 border font-semibold ${mode === m ? 'bg-slate-900 text-white' : 'bg-white'}`}>{m}</button>
                ))}
              </div>
              <div className="flex gap-2">
                <input className="input" inputMode="decimal" placeholder="Amount" value={amount} onChange={(e) => setAmount(e.target.value)} />
                <button className="btn-ghost" disabled={!(Number(amount) > 0)} onClick={() => settle(false)}>Pay</button>
              </div>
              <button className="btn-primary w-full mt-2" onClick={() => settle(true)}>Settle full {inr(data.family.total_udhaar)}</button>
            </div>
          )}
          <h4 className="font-semibold mb-1">History</h4>
          {data.entries.length === 0 && <p className="text-sm text-slate-500">No entries yet.</p>}
          <ul className="divide-y">
            {data.entries.map((e) => (
              <li key={e.type + e.ref} className="py-2 flex justify-between text-sm">
                <span>{e.type === 'UDHAAR' ? `Bill #${e.ref}` : `Payment (${e.mode})`}<br /><span className="text-xs text-slate-500">{new Date(e.at).toLocaleString('en-IN')}</span></span>
                <span className={e.amount > 0 ? 'text-red-600 font-semibold' : 'text-emerald-700 font-semibold'}>{e.amount > 0 ? '+' : '−'}{inr(Math.abs(e.amount))}</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </Modal>
  )
}
