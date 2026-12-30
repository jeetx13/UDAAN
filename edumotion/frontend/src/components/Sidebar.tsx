import { AlertCircle, BookOpenCheck, Film, HelpCircle, Play, PlusSquare, Settings } from 'lucide-react';
import type { HealthResponse, NavTab } from '../types';

interface SidebarProps {
  activeTab: NavTab;
  onSelect: (tab: NavTab) => void;
  videoCount: number;
  health: HealthResponse | null;
}

const ITEMS: Array<{ id: NavTab; label: string; icon: typeof PlusSquare }> = [
  { id: 'create', label: 'Create', icon: PlusSquare },
  { id: 'videos', label: 'My Videos', icon: Film },
  { id: 'library', label: 'Library', icon: BookOpenCheck },
  { id: 'how-it-works', label: 'How it works', icon: HelpCircle },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export function Sidebar({ activeTab, onSelect, videoCount, health }: SidebarProps) {
  const needsAttention = health !== null && !health.offline_ready;

  return (
    <aside className="sidebar">
      <button type="button" className="brand" onClick={() => onSelect('create')}>
        <span className="brand-mark" aria-hidden="true">
          <Play size={13} fill="currentColor" strokeWidth={0} style={{ marginLeft: 1 }} />
        </span>
        <span className="brand-name">EduMotion AI</span>
      </button>

      <nav className="nav-list" aria-label="Main navigation">
        {ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activeTab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              className={`nav-item ${active ? 'active' : ''}`}
              aria-current={active ? 'page' : undefined}
              onClick={() => onSelect(item.id)}
            >
              <Icon size={16} strokeWidth={1.75} />
              <span>{item.label}</span>
              {item.id === 'videos' && videoCount > 0 && (
                <span className="nav-count">{videoCount}</span>
              )}
            </button>
          );
        })}
      </nav>

      {needsAttention && (
        <button
          type="button"
          className="sidebar-alert"
          onClick={() => onSelect('settings')}
        >
          <AlertCircle size={15} />
          <span>Check local setup</span>
        </button>
      )}
    </aside>
  );
}
