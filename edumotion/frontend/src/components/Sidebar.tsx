import { Cpu, Film, HelpCircle, Settings, Sparkles, Video } from 'lucide-react';
import type { HealthResponse, NavTab } from '../types';

interface SidebarProps {
  activeTab: NavTab;
  onSelect: (tab: NavTab) => void;
  videoCount: number;
  health: HealthResponse | null;
}

const ITEMS: Array<{ id: NavTab; label: string; icon: typeof Sparkles }> = [
  { id: 'create', label: 'Create Video', icon: Sparkles },
  { id: 'videos', label: 'My Videos', icon: Film },
  { id: 'how-it-works', label: 'How It Works', icon: HelpCircle },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export function Sidebar({ activeTab, onSelect, videoCount, health }: SidebarProps) {
  const ollamaOnline = health?.ollama.online && health?.ollama.model_available;
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark">
          <Video size={20} strokeWidth={2.2} />
        </div>
        <div className="brand-text">
          <span className="brand-name">EduMotion AI</span>
          <span className="brand-tag">Local Video Studio</span>
        </div>
      </div>

      <nav className="nav-list" aria-label="Primary">
        {ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              className={`nav-item ${isActive ? 'active' : ''}`}
              onClick={() => onSelect(item.id)}
            >
              <Icon size={18} />
              <span>{item.label}</span>
              {item.id === 'videos' && videoCount > 0 && (
                <span className="nav-badge">{videoCount}</span>
              )}
            </button>
          );
        })}
      </nav>

      <div className="sidebar-status">
        <div className="status-row">
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <Cpu size={13} /> Ollama AI
          </span>
          <span className="status-dot">
            <span className={`dot ${ollamaOnline ? 'online' : 'offline'}`} />
            {health ? (ollamaOnline ? 'Ready' : 'Offline') : '…'}
          </span>
        </div>
        <div className="status-row">
          <span>Model</span>
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--cyan)' }}>
            {health?.ollama.selected_model ?? 'gemma4:e2b-it-qat'}
          </span>
        </div>
        <div className="status-row">
          <span>FFmpeg</span>
          <span className="status-dot">
            <span className={`dot ${health?.ffmpeg.available ? 'online' : 'offline'}`} />
            {health ? (health.ffmpeg.available ? '9.1 OK' : 'Missing') : '…'}
          </span>
        </div>
      </div>
    </aside>
  );
}
