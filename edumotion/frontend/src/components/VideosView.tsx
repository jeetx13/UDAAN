import { Download, Film, Trash2 } from 'lucide-react';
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
      <header className="page-header">
        <div>
          <h1 className="page-title">My Videos</h1>
          <p className="page-sub">Videos generated and saved locally in your library.</p>
        </div>
        <button type="button" className="btn-primary" onClick={onCreateNew}>
          New video
        </button>
      </header>

      {videos.length === 0 ? (
        <div className="empty-state">
          <img
            src="/captain_spark/think.png"
            alt="Captain Spark"
            width={58}
            height={101}
            style={{ objectFit: 'contain', marginBottom: 12 }}
          />
          <p style={{ margin: '0 0 6px', fontWeight: 600 }}>No videos yet</p>
          <p style={{ margin: '0 auto 20px', maxWidth: 360, fontSize: 'var(--t-sm)', color: 'var(--ink-secondary)' }}>
            Enter any topic to generate your first narrated educational video.
          </p>
          <button type="button" className="btn-primary" onClick={onCreateNew}>
            Create first video
          </button>
        </div>
      ) : (
        <div className="library-grid">
          {videos.map((v) => {
            const incomplete = v.status !== 'completed';
            return (
              <article key={v.id} className="video-item">
                <button
                  type="button"
                  className="video-thumb-btn"
                  onClick={() => onOpen(v)}
                  aria-label={`Open ${v.lesson?.title ?? v.title}`}
                >
                  <div className={`thumb-wrap${v.status === 'failed' || v.status === 'blocked' ? ' is-failed' : ''}`}>
                    {v.thumbnail_url ? (
                      <img src={v.thumbnail_url} alt={v.lesson?.title ?? v.title} loading="lazy" />
                    ) : (
                      <Film size={22} color={v.status === 'failed' || v.status === 'blocked' ? '#a82e24' : '#666669'} />
                    )}
                    {incomplete ? (
                      <span className={`thumb-status${v.status === 'failed' || v.status === 'blocked' ? ' err' : ''}`}>
                        {v.status === 'failed' ? 'Interrupted' : v.status === 'blocked' ? 'Blocked (math)' : v.status}
                      </span>
                    ) : (
                      <span className="thumb-dur">{formatDuration(v.duration_seconds)}</span>
                    )}
                  </div>
                </button>

                <div>
                  <h3 className="tile-title">{v.lesson?.title ?? v.title}</h3>
                  <p className="tile-meta">
                    {formatSubject(v.subject)}, {formatDate(v.created_at)}
                  </p>
                </div>

                <div className="video-actions">
                  <button
                    type="button"
                    className="btn-secondary"
                    style={{ flex: 1 }}
                    onClick={() => onOpen(v)}
                  >
                    {incomplete ? 'View details' : 'Play'}
                  </button>
                  {v.download_url && (
                    <a
                      className="btn-secondary btn-icon"
                      href={v.download_url}
                      aria-label="Download MP4"
                      title="Download MP4"
                    >
                      <Download size={15} />
                    </a>
                  )}
                  <button
                    type="button"
                    className="btn-ghost-danger"
                    aria-label="Delete video"
                    title="Delete video"
                    onClick={() => onDelete(v.id)}
                  >
                    <Trash2 size={15} />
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
