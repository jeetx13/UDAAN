import { useEffect, useMemo, useRef, useState } from 'react';
import { Download, Film, MoreVertical, Play, Plus, Search, Trash2 } from 'lucide-react';
import { formatDate, formatDuration, formatSubject } from '../api';
import type { VideoJob } from '../types';

interface VideosViewProps {
  videos: VideoJob[];
  onOpen: (job: VideoJob) => void;
  onDelete: (jobId: string) => void;
  onCreateNew: () => void;
}

type SortKey = 'newest' | 'oldest' | 'title' | 'longest';

export function VideosView({ videos, onOpen, onDelete, onCreateNew }: VideosViewProps) {
  const [query, setQuery] = useState('');
  const [subjectFilter, setSubjectFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');
  const [sortBy, setSortBy] = useState<SortKey>('newest');
  const [menuOpenId, setMenuOpenId] = useState<string | null>(null);
  const [brokenThumbs, setBrokenThumbs] = useState<Record<string, boolean>>({});
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const onDocClick = (ev: MouseEvent) => {
      if (!menuOpenId) return;
      const target = ev.target as Node;
      if (containerRef.current && !containerRef.current.querySelector(`[data-menu-wrap="${menuOpenId}"]`)?.contains(target)) {
        setMenuOpenId(null);
      }
    };
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key === 'Escape') setMenuOpenId(null);
    };
    document.addEventListener('mousedown', onDocClick);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDocClick);
      document.removeEventListener('keydown', onKey);
    };
  }, [menuOpenId]);

  const subjects = useMemo(() => {
    const set = new Set<string>();
    videos.forEach((v) => set.add(v.subject || 'general'));
    return Array.from(set).sort();
  }, [videos]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = videos.filter((v) => {
      if (subjectFilter !== 'all' && (v.subject || 'general') !== subjectFilter) return false;
      if (statusFilter !== 'all' && v.status !== statusFilter) return false;
      if (q) {
        const hay = `${v.lesson?.title ?? ''} ${v.title} ${v.topic} ${v.subject}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    return [...list].sort((a, b) => {
      if (sortBy === 'oldest') return a.created_at.localeCompare(b.created_at);
      if (sortBy === 'title') return (a.lesson?.title ?? a.title).localeCompare(b.lesson?.title ?? b.title);
      if (sortBy === 'longest') return (b.duration_seconds ?? 0) - (a.duration_seconds ?? 0);
      return b.created_at.localeCompare(a.created_at);
    });
  }, [videos, query, subjectFilter, statusFilter, sortBy]);

  const counts = useMemo(() => {
    let completed = 0;
    let blocked = 0;
    let failed = 0;
    let running = 0;
    for (const v of videos) {
      if (v.status === 'completed') completed += 1;
      else if (v.status === 'blocked') blocked += 1;
      else if (v.status === 'failed') failed += 1;
      else if (v.status === 'running') running += 1;
    }
    const parts = [`${completed} ${completed === 1 ? 'video' : 'videos'}`];
    if (blocked > 0) parts.push(`${blocked} blocked`);
    if (failed > 0) parts.push(`${failed} interrupted`);
    if (running > 0) parts.push(`${running} running`);
    return parts.join(', ');
  }, [videos]);

  return (
    <div className="page-container" ref={containerRef}>
      <header className="page-header">
        <div>
          <h1 className="page-title">My Videos</h1>
          <p className="page-sub">{counts} saved locally on your computer.</p>
        </div>
        <button type="button" className="btn-primary" onClick={onCreateNew}>
          <Plus size={16} />
          <span>New video</span>
        </button>
      </header>

      {videos.length > 0 && (
        <div className="filter-bar" role="search" aria-label="Filter videos">
          <div className="search-wrap">
            <Search size={16} aria-hidden="true" />
            <input
              type="search"
              className="field-input"
              placeholder="Search title or topic…"
              aria-label="Search videos"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>

          <select
            className="field-select"
            aria-label="Filter by subject"
            value={subjectFilter}
            onChange={(e) => setSubjectFilter(e.target.value)}
          >
            <option value="all">All subjects</option>
            {subjects.map((s) => (
              <option key={s} value={s}>
                {formatSubject(s)}
              </option>
            ))}
          </select>

          <select
            className="field-select"
            aria-label="Filter by status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="all">All statuses</option>
            <option value="completed">Completed</option>
            <option value="blocked">Blocked (math)</option>
            <option value="failed">Interrupted</option>
            <option value="running">Running</option>
          </select>

          <select
            className="field-select"
            aria-label="Sort videos"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as SortKey)}
          >
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
            <option value="title">Title A–Z</option>
            <option value="longest">Longest duration</option>
          </select>
        </div>
      )}

      {videos.length === 0 ? (
        <div className="empty-state">
          <img
            src="/captain_spark/think.png"
            alt="Captain Spark"
            width={72}
            height={112}
            style={{ objectFit: 'contain' }}
          />
          <h2 className="card-title">No videos yet</h2>
          <p className="helper-text" style={{ maxWidth: 380 }}>
            Enter any topic to generate your first narrated, offline educational video.
          </p>
          <button type="button" className="btn-primary" onClick={onCreateNew}>
            Create first video
          </button>
        </div>
      ) : filtered.length === 0 ? (
        <div className="empty-state">
          <h2 className="card-title">No matching videos</h2>
          <p className="helper-text">Try clearing your search or changing the subject/status filters.</p>
          <button
            type="button"
            className="btn-secondary"
            onClick={() => {
              setQuery('');
              setSubjectFilter('all');
              setStatusFilter('all');
            }}
          >
            Clear filters
          </button>
        </div>
      ) : (
        <div className="videos-grid">
          {filtered.map((v) => {
            const incomplete = v.status !== 'completed';
            const isBad = v.status === 'failed' || v.status === 'blocked';
            const menuOpen = menuOpenId === v.id;
            return (
              <article key={v.id} className="video-card">
                <button
                  type="button"
                  className="video-thumb-btn"
                  onClick={() => onOpen(v)}
                  aria-label={`Open ${v.lesson?.title ?? v.title}`}
                >
                  <div className={`thumb-wrap${isBad ? ' is-blocked' : ''}`}>
                    {v.thumbnail_url && !brokenThumbs[v.id] ? (
                      <img
                        src={v.thumbnail_url}
                        alt={v.lesson?.title ?? v.title}
                        decoding="async"
                        onError={() => setBrokenThumbs((prev) => ({ ...prev, [v.id]: true }))}
                      />
                    ) : (
                      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 6, color: isBad ? 'var(--err)' : 'var(--navy-ink-subtle)', fontSize: 'var(--t-xs)' }}>
                        <Film size={28} />
                        <span>{isBad ? 'Not rendered' : 'No preview'}</span>
                      </div>
                    )}
                    {incomplete ? (
                      <span className={`badge thumb-status ${isBad ? 'badge-err' : 'badge-warn'}`}>
                        {v.status === 'failed' ? 'Interrupted' : v.status === 'blocked' ? 'Blocked (math)' : 'Running'}
                      </span>
                    ) : (
                      <span className="thumb-dur">{formatDuration(v.duration_seconds)}</span>
                    )}
                  </div>
                </button>

                <div className="video-meta-row">
                  <span className={`badge badge-${v.subject || 'general'}`}>{formatSubject(v.subject)}</span>
                  <span className="helper-text" style={{ fontSize: 'var(--t-xs)' }}>
                    {formatDate(v.created_at)}
                  </span>
                </div>

                <h3 className="card-title">{v.lesson?.title ?? v.title}</h3>

                <div className="video-actions" data-menu-wrap={v.id}>
                  <button
                    type="button"
                    className={incomplete ? 'btn-secondary' : 'btn-primary'}
                    style={{ flex: 1 }}
                    onClick={() => onOpen(v)}
                  >
                    {!incomplete && <Play size={15} />}
                    <span>{incomplete ? 'View details' : 'Play'}</span>
                  </button>

                  <button
                    type="button"
                    className="btn-secondary btn-icon"
                    aria-label="More options"
                    aria-expanded={menuOpen}
                    aria-haspopup="menu"
                    onClick={() => setMenuOpenId(menuOpen ? null : v.id)}
                  >
                    <MoreVertical size={18} />
                  </button>

                  {menuOpen && (
                    <div className="menu-popover" role="menu">
                      {v.download_url && (
                        <a
                          className="menu-item"
                          role="menuitem"
                          href={v.download_url}
                          onClick={() => setMenuOpenId(null)}
                        >
                          <Download size={15} />
                          <span>Download MP4</span>
                        </a>
                      )}
                      <button
                        type="button"
                        className="menu-item danger"
                        role="menuitem"
                        onClick={() => {
                          setMenuOpenId(null);
                          onDelete(v.id);
                        }}
                      >
                        <Trash2 size={15} />
                        <span>Delete video</span>
                      </button>
                    </div>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
