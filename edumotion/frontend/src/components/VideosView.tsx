import { Download, Film, Play, Plus, Trash2 } from 'lucide-react';
import { formatDate, formatDuration, formatSubject } from '../api';
import type { VideoJob } from '../types';

interface VideosViewProps {
  videos: VideoJob[];
  onOpen: (job: VideoJob) => void;
  onDelete: (jobId: string) => void;
  onCreateNew: () => void;
}

export function VideosView({ videos, onOpen, onDelete, onCreateNew }: VideosViewProps) {
  return (
    <div>
      <header className="view-header">
        <div>
          <h1 className="view-title">My Videos</h1>
          <p className="view-sub">
            Local educational films saved in <code>generated/videos/</code>.
          </p>
        </div>
        <button type="button" className="btn-primary btn-icon-left" onClick={onCreateNew}>
          <Plus size={16} />
          <span>New video</span>
        </button>
      </header>

      {videos.length === 0 ? (
        <div className="surface-block" style={{ textAlign: 'center', padding: '56px 24px' }}>
          <Film size={28} color="var(--ink-muted)" style={{ marginBottom: 12 }} />
          <p style={{ margin: '0 0 6px', fontWeight: 600 }}>No films yet</p>
          <p style={{ margin: '0 auto 20px', maxWidth: 400, fontSize: 'var(--t-sm)', color: 'var(--ink-secondary)' }}>
            Enter any topic to produce your first narrated lesson video locally.
          </p>
          <button type="button" className="btn-primary" onClick={onCreateNew}>
            Create first video
          </button>
        </div>
      ) : (
        <div className="library-grid">
          {videos.map((v) => {
            const showFlag = v.status !== 'completed';
            return (
              <article key={v.id} className="film-item">
                <button
                  type="button"
                  className="film-thumb-btn"
                  onClick={() => onOpen(v)}
                  aria-label={`Open ${v.lesson?.title ?? v.title}`}
                >
                  <div className="frame-thumb">
                    {v.thumbnail_url ? (
                      <img src={v.thumbnail_url} alt={v.lesson?.title ?? v.title} loading="lazy" />
                    ) : (
                      <Film size={22} color="var(--ink-muted)" />
                    )}
                    <span className="frame-code">
                      {v.status === 'completed' ? formatDuration(v.duration_seconds) : v.status}
                    </span>
                    {showFlag && <span className="frame-flag">{v.status}</span>}
                  </div>
                </button>

                <div>
                  <h3 className="frame-title">{v.lesson?.title ?? v.title}</h3>
                  <p className="frame-copy" style={{ marginTop: 3 }}>
                    {formatSubject(v.subject)} · {formatDate(v.created_at)}
                  </p>
                </div>

                <div className="film-actions">
                  <button
                    type="button"
                    className="btn-secondary btn-icon-left"
                    style={{ flex: 1, minHeight: 38 }}
                    onClick={() => onOpen(v)}
                  >
                    <Play size={13} />
                    <span>{v.status === 'completed' ? 'Watch' : 'Inspect'}</span>
                  </button>
                  {v.download_url && (
                    <a
                      className="btn-secondary"
                      style={{ minHeight: 38, width: 40, padding: 0 }}
                      href={v.download_url}
                      aria-label="Download MP4"
                      title="Download MP4"
                    >
                      <Download size={14} />
                    </a>
                  )}
                  <button
                    type="button"
                    className="btn-danger"
                    style={{ minHeight: 38, width: 40, padding: 0 }}
                    aria-label="Delete video"
                    title="Delete video"
                    onClick={() => onDelete(v.id)}
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
