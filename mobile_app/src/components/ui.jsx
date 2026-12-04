import React from 'react'

export function Toasts({ items }) {
  return (
    <div className="fixed top-2 left-1/2 -translate-x-1/2 z-[100] w-[94%] max-w-md space-y-2 pointer-events-none">
      {items.map((t) => (
        <div key={t.id} className={`rounded-xl px-4 py-3 text-white shadow-lg text-sm font-medium ${
          t.type === 'error' ? 'bg-red-600' : t.type === 'warn' ? 'bg-amber-600' : 'bg-emerald-700'}`}>
          {t.msg}
        </div>
      ))}
    </div>
  )
}

export function Modal({ title, onClose, children, side = false }) {
  return (
    <div className="fixed inset-0 z-50 bg-black/50 flex items-end sm:items-center justify-center" onClick={onClose}>
      <div onClick={(e) => e.stopPropagation()}
        className={`bg-white w-full ${side ? 'sm:max-w-lg' : 'sm:max-w-md'} max-h-[92vh] overflow-y-auto rounded-t-3xl sm:rounded-3xl p-4`}>
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-lg font-bold">{title}</h3>
          <button className="text-2xl px-2" onClick={onClose} aria-label="Close">×</button>
        </div>
        {children}
      </div>
    </div>
  )
}

export function Field({ label, children }) {
  return (
    <label className="block mb-3">
      <span className="text-xs font-semibold text-slate-500">{label}</span>
      {children}
    </label>
  )
}
