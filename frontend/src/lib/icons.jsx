import {
  ArrowLeftRight,
  Banknote,
  Briefcase,
  Car,
  Circle,
  Coffee,
  CreditCard,
  Gift,
  Landmark,
  QrCode,
  Receipt,
  ShoppingBag,
  Utensils,
  Wallet,
} from 'lucide-react';

const ICON_MAP = {
  utensils: Utensils,
  coffee: Coffee,
  car: Car,
  receipt: Receipt,
  'shopping-bag': ShoppingBag,
  briefcase: Briefcase,
  gift: Gift,
  circle: Circle,
  wallet: Wallet,
  landmark: Landmark,
  'qr-code': QrCode,
  banknote: Banknote,
  'credit-card': CreditCard,
  transfer: ArrowLeftRight,
};

export const WALLET_ICON_OPTIONS = [
  { value: 'qr-code', label: 'QRIS' },
  { value: 'landmark', label: 'Bank' },
  { value: 'wallet', label: 'E-Wallet' },
  { value: 'banknote', label: 'Tunai' },
  { value: 'credit-card', label: 'Kartu' },
];

export const WALLET_COLOR_OPTIONS = [
  '#6366f1',
  '#3b82f6',
  '#0ea5e9',
  '#10b981',
  '#22c55e',
  '#f59e0b',
  '#ec4899',
];

export function AppIcon({ name, className = 'w-4 h-4', style }) {
  const Icon = ICON_MAP[name] || Circle;
  return <Icon className={className} style={style} />;
}
