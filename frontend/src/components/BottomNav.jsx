import { CreditCard, MessageCircle, PieChart } from 'lucide-react';

const TABS = [
  { id: 'chat', label: 'Chat AI', Icon: MessageCircle },
  { id: 'dashboard', label: 'Dashboard', Icon: PieChart },
  { id: 'wallets', label: 'Dompet', Icon: CreditCard },
];

export function BottomNav({ activeTab, onChange }) {
  return (
    <nav className="bg-white dark:bg-slate-900 border-t border-slate-200 dark:border-slate-800 px-6 pt-2 flex items-center justify-around shrink-0 safe-bottom z-10">
      {TABS.map(({ id, label, Icon }) => {
        const active = activeTab === id;
        return (
          <button
            key={id}
            type="button"
            onClick={() => onChange(id)}
            className={`flex flex-col items-center gap-1 transition px-3 py-0.5 ${
              active
                ? 'text-indigo-600 dark:text-indigo-400'
                : 'text-slate-400 hover:text-slate-600 dark:hover:text-slate-200'
            }`}
          >
            <Icon className="w-5 h-5" />
            <span className="text-[10px] font-semibold">{label}</span>
          </button>
        );
      })}
    </nav>
  );
}
