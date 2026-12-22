import { useEffect, useState } from 'react';
import { Trash2, X } from 'lucide-react';
import { WALLET_COLOR_OPTIONS, WALLET_ICON_OPTIONS } from '../lib/icons';

export function WalletModal({ open, initialWallet, onClose, onSave, onDelete }) {
  const isEdit = Boolean(initialWallet?.id);
  const [name, setName] = useState('');
  const [type, setType] = useState('ewallet');
  const [initialBalance, setInitialBalance] = useState('0');
  const [icon, setIcon] = useState('wallet');
  const [color, setColor] = useState('#6366f1');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!open) return;
    setError('');
    if (initialWallet) {
      setName(initialWallet.name || '');
      setType(initialWallet.type || 'ewallet');
      setInitialBalance(String(initialWallet.initial_balance ?? 0));
      setIcon(initialWallet.icon || 'wallet');
      setColor(initialWallet.color || '#6366f1');
    } else {
      setName('');
      setType('ewallet');
      setInitialBalance('0');
      setIcon('wallet');
      setColor('#6366f1');
    }
  }, [open, initialWallet]);

  if (!open) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!name.trim()) {
      setError('Nama dompet wajib diisi.');
      return;
    }
    const bal = parseInt(initialBalance || '0', 10);
    if (Number.isNaN(bal)) {
      setError('Saldo awal harus berupa angka bulat.');
      return;
    }
    setSaving(true);
    try {
      await onSave(
        {
          name: name.trim(),
          type,
          initial_balance: bal,
          icon,
          color,
        },
        initialWallet?.id || null,
      );
      onClose();
    } catch (err) {
      setError(err.message || 'Gagal menyimpan dompet.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-40 bg-black/50 backdrop-blur-[1px] flex items-end sm:items-center justify-center p-0 sm:p-4">
      <div className="w-full sm:max-w-[390px] bg-white dark:bg-slate-900 rounded-t-3xl sm:rounded-3xl border border-slate-200 dark:border-slate-800 shadow-2xl">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="text-sm font-bold">{isEdit ? 'Edit Dompet' : 'Tambah Dompet'}</h3>
          <button
            type="button"
            onClick={onClose}
            className="w-8 h-8 rounded-full flex items-center justify-center hover:bg-slate-100 dark:hover:bg-slate-800 transition"
            aria-label="Tutup"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-4 space-y-3 text-xs">
          <div>
            <label className="block font-semibold mb-1 text-slate-600 dark:text-slate-300">
              Nama Dompet
            </label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Contoh: OVO, BCA, SeaBank"
              className="w-full rounded-xl bg-slate-100 dark:bg-slate-800 px-3 py-2 outline-none focus:ring-2 focus:ring-indigo-500/50"
            />
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <div>
              <label className="block font-semibold mb-1 text-slate-600 dark:text-slate-300">
                Tipe
              </label>
              <select
                value={type}
                onChange={(e) => setType(e.target.value)}
                className="w-full rounded-xl bg-slate-100 dark:bg-slate-800 px-3 py-2 outline-none focus:ring-2 focus:ring-indigo-500/50"
              >
                <option value="ewallet">E-Wallet</option>
                <option value="bank">Bank</option>
                <option value="cash">Cash / Tunai</option>
                <option value="card">Kartu</option>
              </select>
            </div>
            <div>
              <label className="block font-semibold mb-1 text-slate-600 dark:text-slate-300">
                Ikon
              </label>
              <select
                value={icon}
                onChange={(e) => setIcon(e.target.value)}
                className="w-full rounded-xl bg-slate-100 dark:bg-slate-800 px-3 py-2 outline-none focus:ring-2 focus:ring-indigo-500/50"
              >
                {WALLET_ICON_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="block font-semibold mb-1 text-slate-600 dark:text-slate-300">
              Saldo Awal (Rp)
            </label>
            <input
              type="number"
              step="1"
              value={initialBalance}
              onChange={(e) => setInitialBalance(e.target.value)}
              className="w-full rounded-xl bg-slate-100 dark:bg-slate-800 px-3 py-2 text-sm font-semibold outline-none focus:ring-2 focus:ring-indigo-500/50"
            />
          </div>

          <div>
            <label className="block font-semibold mb-1 text-slate-600 dark:text-slate-300">
              Warna
            </label>
            <div className="flex items-center gap-2">
              {WALLET_COLOR_OPTIONS.map((c) => (
                <button
                  key={c}
                  type="button"
                  onClick={() => setColor(c)}
                  className={`w-6 h-6 rounded-full transition ${
                    color === c ? 'ring-2 ring-offset-2 ring-indigo-500 dark:ring-offset-slate-900' : ''
                  }`}
                  style={{ backgroundColor: c }}
                  aria-label={`Pilih warna ${c}`}
                />
              ))}
            </div>
          </div>

          {error && (
            <p className="text-rose-500 bg-rose-500/10 rounded-xl px-3 py-2 font-medium">{error}</p>
          )}

          <div className="flex items-center gap-2 pt-1 safe-bottom">
            {isEdit && onDelete && (
              <button
                type="button"
                onClick={async () => {
                  setSaving(true);
                  try {
                    await onDelete(initialWallet);
                    onClose();
                  } catch (err) {
                    setError(err.message || 'Gagal menonaktifkan dompet.');
                  } finally {
                    setSaving(false);
                  }
                }}
                className="p-2.5 rounded-xl bg-rose-500/15 text-rose-500 hover:bg-rose-500/25 transition"
                title="Nonaktifkan dompet"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            )}
            <button
              type="button"
              onClick={onClose}
              className="flex-1 py-2.5 rounded-xl bg-slate-100 dark:bg-slate-800 font-semibold hover:bg-slate-200 dark:hover:bg-slate-700 transition"
            >
              Batal
            </button>
            <button
              type="submit"
              disabled={saving}
              className="flex-1 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold disabled:opacity-60 transition"
            >
              {saving ? 'Menyimpan...' : 'Simpan'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
