import { BookOpenCheck, Film, HelpCircle, Play, PlusCircle, Settings } from 'lucide-react';
import type { HealthResponse, NavTab } from '../types';

interface SidebarProps {
  activeTab: NavTab;
  onSelect: (tab: NavTab) => void;
  videoCount: number;
  health: HealthResponse | null;
}

const ITEMS: Array<{ id: NavTab; label: string; icon: typeof PlusCircle }> = [
  { id: 'create', label: 'Create', icon: PlusCircle },
  { id: 'videos', label: 'My Videos', icon: Film },
  { id: 'library', label: 'Library', icon: BookOpenCheck },
  { id: 'how-it-works', label: 'How it works', icon: HelpCircle },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export function Sidebar({ activeTab, onSelect, videoCount, health }: SidebarProps) {
  const ready = health === null || health.offline_ready;

  return (
    <aside className="sidebar">
      <button type="button" className="brand" onClick={() => onSelect('create')}>
        <span className="brand-mark" aria-hidden="true">
          <Play size={15} fill="currentColor" strokeWidth={0} style={{ marginLeft: 1 }} />
        </span>
        <span className="brand-text">
          <span className="brand-name">UDAAN</span>
          <span className="brand-sub">EduMotion AI</span>
        </span>
      </button>

      <nav className="nav-list" aria-label="Main navigation">
        {ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activeTab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              className={`nav-item${active ? ' active' : ''}`}
              aria-current={active ? 'page' : undefined}
              onClick={() => onSelect(item.id)}
            >
              <Icon size={18} strokeWidth={1.9} aria-hidden="true" />
              <span>{item.label}</span>
              {item.id === 'videos' && videoCount > 0 && (
                <span className="nav-count">{videoCount}</span>
              )}
            </button>
          );
        })}
      </nav>

      <div className="sidebar-footer">
        <button
          type="button"
          className={`sidebar-status${ready ? '' : ' warn'}`}
          onClick={() => onSelect('settings')}
        >
          <span className={`status-dot${ready ? '' : ' warn'}`} aria-hidden="true" />
          <span>{health === null ? 'Checking local setup…' : ready ? 'Offline ready' : 'Check local setup'}</span>
        </button>
      </div>
    </aside>
  );
}
