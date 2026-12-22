import { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import { todayISO } from '../lib/format';

export function TransactionModal({
  open,
  initialTx,
  categories,
  wallets,
  onClose,
  onSave,
}) {
  const isEdit = Boolean(initialTx?.id);
  const [kind, setKind] = useState('expense');
  const [amount, setAmount] = useState('');
  const [txDate, setTxDate] = useState(todayISO());
  const [txTime, setTxTime] = useState('');
  const [categoryId, setCategoryId] = useState('');
  const [walletId, setWalletId] = useState('');
  const [targetWalletId, setTargetWalletId] = useState('');
  const [merchant, setMerchant] = useState('');
  const [note, setNote] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!open) return;
    setError('');
    if (initialTx) {
      setKind(initialTx.kind || 'expense');
      setAmount(String(initialTx.amount || ''));
      setTxDate(initialTx.tx_date || todayISO());
      setTxTime(initialTx.tx_time || '');
      setCategoryId(initialTx.category_id ? String(initialTx.category_id) : '');
      setWalletId(initialTx.wallet_id ? String(initialTx.wallet_id) : '');
      setTargetWalletId(initialTx.target_wallet_id ? String(initialTx.target_wallet_id) : '');
      setMerchant(initialTx.merchant || '');
      setNote(initialTx.note || '');
    } else {
      const defaultExp = categories.find((c) => c.kind === 'expense');
      setKind('expense');
      setAmount('');
      setTxDate(todayISO());
      setTxTime('');
      setCategoryId(defaultExp ? String(defaultExp.id) : '');
      setWalletId(wallets[0] ? String(wallets[0].id) : '');
      setTargetWalletId(wallets[1] ? String(wallets[1].id) : '');
      setMerchant('');
      setNote('');
    }
  }, [open, initialTx, categories, wallets]);

  if (!open) return null;

  const filteredCategories = categories.filter((c) => c.kind === kind);

  const handleKindChange = (nextKind) => {
    setKind(nextKind);
    if (nextKind === 'transfer') {
      setCategoryId('');
      if (!walletId && wallets[0]) setWalletId(String(wallets[0].id));
      if (!targetWalletId && wallets[1]) setTargetWalletId(String(wallets[1].id));
    } else {
      setTargetWalletId('');
      const match = categories.find((c) => c.kind === nextKind && String(c.id) === categoryId);
      if (!match) {
        const first = categories.find((c) => c.kind === nextKind);
        setCategoryId(first ? String(first.id) : '');
      }
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    const parsedAmount = Number(String(amount).replace(/[^\d]/g, ''));
    if (!Number.isInteger(parsedAmount) || parsedAmount <= 0) {
      setError('Nominal harus berupa angka lebih dari 0.');
      return;
    }
    if (kind === 'transfer') {
      if (!walletId || !targetWalletId || walletId === targetWalletId) {
        setError('Transfer wajib memilih dompet sumber dan tujuan yang berbeda.');
        return;
      }
    }

    const payload = {
      kind,
      amount: parsedAmount,
      tx_date: txDate,
      tx_time: txTime.trim() || null,
      category_id: kind === 'transfer' ? null : categoryId ? Number(categoryId) : null,
      wallet_id: walletId ? Number(walletId) : null,
      target_wallet_id: kind === 'transfer' ? Number(targetWalletId) : null,
      merchant: merchant.trim() || null,
      note: note.trim() || null,
    };

    if (isEdit) {
      payload.needs_review = 0;
    } else {
      payload.source = 'manual';
    }

    setSaving(true);
    try {
      await onSave(payload, initialTx?.id || null);
      onClose();
    } catch (err) {
      setError(err.message || 'Gagal menyimpan transaksi.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-40 bg-black/50 backdrop-blur-[1px] flex items-end sm:items-center justify-center p-0 sm:p-4">
      <div className="w-full sm:max-w-[400px] bg-white dark:bg-slate-900 rounded-t-3xl sm:rounded-3xl border border-slate-200 dark:border-slate-800 shadow-2xl max-h-[90vh] flex flex-col">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between shrink-0">
          <h3 className="text-sm font-bold">{isEdit ? 'Edit Transaksi' : 'Tambah Transaksi Manual'}</h3>
          <button
            type="button"
            onClick={onClose}
            className="w-8 h-8 rounded-full flex items-center justify-center hover:bg-slate-100 dark:hover:bg-slate-800 transition"
            aria-label="Tutup"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-4 space-y-3 overflow-y-auto text-xs">
          {/* Kind Tabs */}
          <div className="grid grid-cols-3 gap-1.5 bg-slate-100 dark:bg-slate-800 p-1 rounded-xl">
            {[
              { id: 'expense', label: 'Keluar' },
              { id: 'income', label: 'Masuk' },
              { id: 'transfer', label: 'Transfer' },
            ].map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => handleKindChange(item.id)}
                className={`py-1.5 rounded-lg font-semibold transition ${
                  kind === item.id
                    ? 'bg-white dark:bg-slate-700 text-indigo-600 dark:text-indigo-400 shadow-sm'
                    : 'text-slate-500 dark:text-slate-400'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          {/* Amount */}
          <div>
            <label className="block font-semibold mb-1 text-slate-600 dark:text-slate-300">
              Nominal (Rp)
            </label>
            <input
              type="number"
              min="1"
              step="1"
              required
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              placeholder="25000"
              className="w-full rounded-xl bg-slate-100 dark:bg-slate-800 px-3 py-2 text-sm font-semibold outline-none focus:ring-2 focus:ring-indigo-500/50"
            />
          </div>

          {/* Date & Time */}
          <div className="grid grid-cols-2 gap-2.5">
            <div>
              <label className="block font-semibold mb-1 text-slate-600 dark:text-slate-300">
                Tanggal
              </label>
              <input
                type="date"
                required
                value={txDate}
                onChange={(e) => setTxDate(e.target.value)}
                className="w-full rounded-xl bg-slate-100 dark:bg-slate-800 px-3 py-2 outline-none focus:ring-2 focus:ring-indigo-500/50"
              />
            </div>
            <div>
              <label className="block font-semibold mb-1 text-slate-600 dark:text-slate-300">
                Jam (opsional)
              </label>
              <input
                type="time"
                value={txTime}
                onChange={(e) => setTxTime(e.target.value)}
                className="w-full rounded-xl bg-slate-100 dark:bg-slate-800 px-3 py-2 outline-none focus:ring-2 focus:ring-indigo-500/50"
              />
            </div>
          </div>

          {/* Category (non-transfer) */}
          {kind !== 'transfer' && (
            <div>
              <label className="block font-semibold mb-1 text-slate-600 dark:text-slate-300">
                Kategori
              </label>
              <select
                value={categoryId}
                onChange={(e) => setCategoryId(e.target.value)}
                className="w-full rounded-xl bg-slate-100 dark:bg-slate-800 px-3 py-2 outline-none focus:ring-2 focus:ring-indigo-500/50"
              >
                <option value="">-- Tanpa kategori --</option>
                {filteredCategories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
          )}

          {/* Wallet / Target Wallet */}
          <div className={kind === 'transfer' ? 'grid grid-cols-2 gap-2.5' : ''}>
            <div>
              <label className="block font-semibold mb-1 text-slate-600 dark:text-slate-300">
                {kind === 'transfer' ? 'Dari Dompet' : 'Dompet'}
              </label>
              <select
                value={walletId}
                onChange={(e) => setWalletId(e.target.value)}
                className="w-full rounded-xl bg-slate-100 dark:bg-slate-800 px-3 py-2 outline-none focus:ring-2 focus:ring-indigo-500/50"
              >
                <option value="">-- Belum dipilih --</option>
                {wallets.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.name}
                  </option>
                ))}
              </select>
            </div>
            {kind === 'transfer' && (
              <div>
                <label className="block font-semibold mb-1 text-slate-600 dark:text-slate-300">
                  Ke Dompet
                </label>
                <select
                  value={targetWalletId}
                  onChange={(e) => setTargetWalletId(e.target.value)}
                  className="w-full rounded-xl bg-slate-100 dark:bg-slate-800 px-3 py-2 outline-none focus:ring-2 focus:ring-indigo-500/50"
                >
                  <option value="">-- Pilih tujuan --</option>
                  {wallets.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.name}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>

          {/* Merchant & Note */}
          <div>
            <label className="block font-semibold mb-1 text-slate-600 dark:text-slate-300">
              Merchant (opsional)
            </label>
            <input
              type="text"
              value={merchant}
              onChange={(e) => setMerchant(e.target.value)}
              placeholder="Contoh: Indomaret, Kopi Kenangan"
              className="w-full rounded-xl bg-slate-100 dark:bg-slate-800 px-3 py-2 outline-none focus:ring-2 focus:ring-indigo-500/50"
            />
          </div>
          <div>
            <label className="block font-semibold mb-1 text-slate-600 dark:text-slate-300">
              Catatan (opsional)
            </label>
            <input
              type="text"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Ringkasan singkat"
              className="w-full rounded-xl bg-slate-100 dark:bg-slate-800 px-3 py-2 outline-none focus:ring-2 focus:ring-indigo-500/50"
            />
          </div>

          {error && (
            <p className="text-rose-500 bg-rose-500/10 rounded-xl px-3 py-2 font-medium">{error}</p>
          )}

          <div className="flex items-center gap-2 pt-1 safe-bottom">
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
