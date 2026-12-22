const MONTHS_SHORT = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des'];
const MONTHS_FULL = [
  'Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni',
  'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember',
];

export function formatRupiah(amount) {
  const num = Number(amount || 0);
  const abs = Math.abs(Math.round(num));
  const formatted = abs.toLocaleString('id-ID');
  return num < 0 ? `-Rp ${formatted}` : `Rp ${formatted}`;
}

export function formatShortRupiah(amount) {
  const num = Number(amount || 0);
  const abs = Math.abs(num);
  if (abs >= 1_000_000) {
    const val = (abs / 1_000_000).toFixed(abs % 1_000_000 === 0 ? 0 : 1).replace('.', ',');
    return `${num < 0 ? '-' : ''}${val}jt`;
  }
  if (abs >= 1_000) {
    const val = Math.round(abs / 1_000);
    return `${num < 0 ? '-' : ''}${val}rb`;
  }
  return `${num}`;
}

export function currentMonthISO() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  return `${y}-${m}`;
}

export function todayISO() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  const d = String(now.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export function shiftMonth(monthISO, delta) {
  const [y, m] = monthISO.split('-').map(Number);
  const d = new Date(y, m - 1 + delta, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
}

export function formatMonthShort(monthISO) {
  const [y, m] = (monthISO || '').split('-').map(Number);
  if (!y || !m || m < 1 || m > 12) return monthISO;
  return `${MONTHS_SHORT[m - 1]} ${y}`;
}

export function formatMonthFull(monthISO) {
  const [y, m] = (monthISO || '').split('-').map(Number);
  if (!y || !m || m < 1 || m > 12) return monthISO;
  return `${MONTHS_FULL[m - 1]} ${y}`;
}

export function formatTxDate(isoDate) {
  const parts = (isoDate || '').split('-').map(Number);
  if (parts.length !== 3) return isoDate || '';
  const [y, m, d] = parts;
  if (!y || !m || !d || m < 1 || m > 12) return isoDate;
  return `${d} ${MONTHS_SHORT[m - 1]} ${y}`;
}
