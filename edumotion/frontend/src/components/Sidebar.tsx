import { Film, Clapperboard, GitBranch, SlidersHorizontal, PlusSquare } from 'lucide-react';
import type { HealthResponse, NavTab } from '../types';

interface SidebarProps {
  activeTab: NavTab;
  onSelect: (tab: NavTab) => void;
  videoCount: number;
  health: HealthResponse | null;
}

const ITEMS: Array<{ id: NavTab; label: string; icon: typeof PlusSquare }> = [
  { id: 'create', label: 'Create Video', icon: PlusSquare },
  { id: 'videos', label: 'My Videos', icon: Film },
  { id: 'how-it-works', label: 'How It Works', icon: GitBranch },
  { id: 'settings', label: 'Settings', icon: SlidersHorizontal },
];

export function Sidebar({ activeTab, onSelect, videoCount, health }: SidebarProps) {
  const ollamaReady = Boolean(health?.ollama.online && health?.ollama.model_available);
  const offlineReady = Boolean(health?.offline_ready);

  return (
    <aside className="sidebar">
      <button type="button" className="brand" onClick={() => onSelect('create')}>
        <span className="brand-mark" aria-hidden="true">
          <Clapperboard size={15} strokeWidth={2} />
        </span>
        <span style={{ display: 'flex', flexDirection: 'column' }}>
          <span className="brand-name">EduMotion AI</span>
          <span className="brand-sub">Offline Film Studio</span>
        </span>
      </button>

      <nav className="nav-list" aria-label="Primary navigation">
        {ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              className={`nav-item ${isActive ? 'active' : ''}`}
              aria-current={isActive ? 'page' : undefined}
              onClick={() => onSelect(item.id)}
            >
              <Icon size={16} strokeWidth={1.8} />
              <span>{item.label}</span>
              {item.id === 'videos' && videoCount > 0 && (
                <span className="nav-count">{videoCount}</span>
              )}
            </button>
          );
        })}
      </nav>

      <div className="sidebar-footer">
        <div className="sys-line">
          <span>Ollama</span>
          <span className="sys-state">
            <span className={`sys-dot ${ollamaReady ? 'ok' : health ? 'err' : ''}`} />
            {health ? (ollamaReady ? 'Local' : 'Offline') : '…'}
          </span>
        </div>
        <div className="sys-line">
          <span>Voice</span>
          <span className="sys-state">
            {health?.tts.neural_available ? 'Neural' : health?.tts.available ? 'SAPI5' : 'Off'}
          </span>
        </div>
        <div className="sys-line">
          <span>Mode</span>
          <span className="sys-state">{offlineReady ? 'Offline ready' : 'Check setup'}</span>
        </div>
      </div>
    </aside>
  );
}
