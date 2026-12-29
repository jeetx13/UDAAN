import { useRef, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  Check,
  Download,
  Film,
  Loader2,
  RotateCcw,
} from 'lucide-react';
import { formatBytes, formatDuration, formatSubject } from '../api';
import type { VideoJob } from '../types';

interface JobWorkspaceProps {
  job: VideoJob;
  onBack: () => void;
  onRegenerate: (job: VideoJob) => void;
}

const STAGES: Array<{ key: string; label: string }> = [
  { key: 'topic', label: 'Connect to local model' },
  { key: 'lesson', label: 'Plan lesson and scenes' },
  { key: 'voice', label: 'Generate narration' },
  { key: 'visuals', label: 'Render scene visuals' },
  { key: 'render', label: 'Export MP4 and run checks' },
];

const STAGE_INDEX: Record<string, number> = {
  queued: 0,
  connecting_ai: 0,
  planning: 1,
  reviewing: 1,
  narration: 2,
  rendering: 3,
  assembling: 4,
  qa: 4,
  completed: 5,
  error: -1,
};

function formatAccuracyStatus(status: string | undefined): string {
  switch (status) {
    case 'deterministically_verified':
      return 'Deterministically verified';
    case 'cross_checked_local':
    case 'passed':
      return 'Cross-checked by local review';
    default:
      return 'Needs manual verification';
  }
}

function cleanDisplayText(text: string): string {
  return text.replace(/\$\$([^$]+)\$\$/g, '$1').replace(/\$([^$]+)\$/g, '$1');
}

export function JobWorkspace({ job, onBack, onRegenerate }: JobWorkspaceProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [activeScene, setActiveScene] = useState(0);
  const [selectedOption, setSelectedOption] = useState<string | null>(null);

  const stageIdx = STAGE_INDEX[job.stage] ?? 0;
  const isCompleted = job.status === 'completed';
  const isFailed = job.status === 'failed';
  const lesson = job.lesson;
  const qa = job.qa_report;

  const jumpToScene = (sceneIndex: number) => {
    setActiveScene(sceneIndex);
    const vid = videoRef.current;
    if (!vid || !lesson) return;
    let offset = 0;
    for (let i = 0; i < sceneIndex; i++) {
      offset += lesson.scenes[i].actual_duration_seconds ?? lesson.scenes[i].duration_seconds;
    }
    vid.currentTime = Math.max(0, offset + 0.05);
    vid.play().catch(() => {});
  };

  const handleTimeUpdate = () => {
    const vid = videoRef.current;
    if (!vid || !lesson) return;
    const t = vid.currentTime;
    let acc = 0;
    for (let i = 0; i < lesson.scenes.length; i++) {
      acc += lesson.scenes[i].actual_duration_seconds ?? lesson.scenes[i].duration_seconds;
      if (t < acc) {
        if (i !== activeScene) setActiveScene(i);
        return;
      }
    }
  };

  return (
    <div>
      <div className="back-row">
        <button type="button" className="btn-link" onClick={onBack}>
          <ArrowLeft size={15} />
          <span>Back</span>
        </button>
      </div>

      <header className="page-header" style={{ alignItems: 'flex-start' }}>
        <div style={{ minWidth: 0 }}>
          <h1 className="page-title">{lesson?.title ?? job.title}</h1>
          <p className="page-sub">
            {formatSubject(job.subject)}, age {job.age}
          </p>
        </div>

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {isCompleted && job.download_url && (
            <a className="btn-primary" href={job.download_url}>
              <Download size={15} />
              <span>Download MP4</span>
            </a>
          )}
          <button
            type="button"
            className="btn-secondary"
            onClick={() => onRegenerate(job)}
            disabled={job.status === 'running'}
          >
            <RotateCcw size={14} />
            <span>Regenerate</span>
          </button>
        </div>
      </header>

      {/* Progress */}
      {!isCompleted && (
        <section className="progress-panel">
          <div className="progress-top">
            <div className="progress-msg">
              {isFailed ? 'Generation failed' : job.message}
            </div>
            <div className="progress-pct" style={{ color: isFailed ? 'var(--err)' : 'var(--accent)' }}>
              {job.progress}%
            </div>
          </div>

          <div
            className="progress-bar"
            role="progressbar"
            aria-valuenow={job.progress}
            aria-valuemin={0}
            aria-valuemax={100}
          >
            <div className="progress-fill" style={{ width: `${job.progress}%` }} />
          </div>

          <div className="stage-steps">
            {STAGES.map((st, idx) => {
              const done = !isFailed && stageIdx > idx;
              const active = !isFailed && stageIdx === idx;
              return (
                <div key={st.key} className={`stage-row ${done ? 'done' : active ? 'active' : ''}`}>
                  {done ? (
                    <Check size={15} style={{ flexShrink: 0 }} />
                  ) : active ? (
                    <Loader2 size={15} className="spin" style={{ flexShrink: 0 }} />
                  ) : (
                    <span className="stage-idx">{idx + 1}</span>
                  )}
                  <span>{st.label}</span>
                </div>
              );
            })}
          </div>

          <div className="log-meta tabular">
            Elapsed {job.elapsed_seconds.toFixed(1)}s
            {job.logs.length > 0 ? ` — ${job.logs[job.logs.length - 1].message}` : ''}
          </div>

          {isFailed && job.error && (
            <div className="notice notice-err" role="alert">
              <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
              <div>{job.error}</div>
            </div>
          )}
        </section>
      )}

      {/* Video Player & Chapters — Dark Slate Screening Room */}
      {isCompleted && job.video_url && (
        <section className="screening-room">
          <div className="video-box">
            <video
              ref={videoRef}
              src={job.video_url}
              controls
              preload="metadata"
              playsInline
              poster={job.thumbnail_url ?? undefined}
              onTimeUpdate={handleTimeUpdate}
            />
            <div className="video-caption-bar tabular">
              <span>{formatDuration(job.duration_seconds)}</span>
              <span>{job.audio_mode ?? 'No audio'}</span>
              <span>{formatBytes(job.video_size_bytes)}</span>
            </div>
          </div>

          <div className="chapter-pane">
            <h2 className="section-heading-dark">Chapters</h2>
            <div className="chapter-list">
              {(lesson?.scenes ?? []).map((sc, idx) => (
                <button
                  key={sc.scene_number}
                  type="button"
                  className={`chapter-item ${activeScene === idx ? 'current' : ''}`}
                  onClick={() => jumpToScene(idx)}
                >
                  <span className="chapter-idx">{String(sc.scene_number).padStart(2, '0')}</span>
                  <span className="chapter-name">{sc.title}</span>
                  <span className="chapter-time">
                    {formatDuration(sc.actual_duration_seconds ?? sc.duration_seconds)}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </section>
      )}

      {/* Lesson Overview & Quick Check */}
      {lesson && (
        <section className="lesson-notes">
          <div>
            <h2 className="section-heading">Lesson overview</h2>
            <p style={{ marginTop: 0 }}>{lesson.story_arc}</p>
            <ul style={{ margin: '12px 0 0', paddingLeft: 18 }}>
              {lesson.learning_objectives.map((obj) => (
                <li key={obj} style={{ marginBottom: 4 }}>{obj}</li>
              ))}
            </ul>
            {lesson.accuracy_review && (
              <p style={{ marginTop: 14, fontSize: 'var(--t-xs)', color: 'var(--ink-muted)' }}>
                Accuracy: {formatAccuracyStatus(lesson.accuracy_review.status)}
                {lesson.accuracy_review.caveats.length > 0
                  ? `. ${lesson.accuracy_review.caveats.map(cleanDisplayText).join(' ')}`
                  : ''}
              </p>
            )}
          </div>

          <div>
            <h2 className="section-heading">Quick check</h2>
            <p style={{ marginTop: 0, color: 'var(--ink)', fontWeight: 500 }}>
              {lesson.quick_check.question}
            </p>
            <div className="quiz-list">
              {lesson.quick_check.options.map((opt, idx) => {
                const isSelected = selectedOption === opt;
                const isCorrect = opt === lesson.quick_check.correct_answer;
                const cls =
                  selectedOption === null
                    ? 'quiz-option'
                    : isCorrect
                    ? 'quiz-option correct'
                    : isSelected
                    ? 'quiz-option wrong'
                    : 'quiz-option';
                return (
                  <button
                    key={opt}
                    type="button"
                    className={cls}
                    onClick={() => setSelectedOption(opt)}
                  >
                    <span style={{ color: 'var(--ink-muted)', fontSize: 'var(--t-xs)', width: 16 }}>
                      {String.fromCharCode(65 + idx)}
                    </span>
                    <span>{opt}</span>
                  </button>
                );
              })}
            </div>
            {selectedOption !== null && (
              <p style={{ marginTop: 12, fontSize: 'var(--t-xs)' }}>
                <strong style={{ color: selectedOption === lesson.quick_check.correct_answer ? 'var(--ok)' : 'var(--err)' }}>
                  {selectedOption === lesson.quick_check.correct_answer ? 'Correct. ' : 'Not quite. '}
                </strong>
                {lesson.quick_check.explanation}
              </p>
            )}
          </div>
        </section>
      )}

      {/* Scene Previews */}
      {lesson && (
        <section className="scenes-section">
          <h2 className="section-heading">Scenes ({lesson.scenes.length})</h2>
          <div className="scenes-grid">
            {lesson.scenes.map((sc, idx) => {
              const state = job.scene_states?.[String(sc.scene_number)] ?? (isCompleted ? 'done' : 'pending');
              const showStatus = state !== 'done';
              return (
                <article key={sc.scene_number} className="scene-tile">
                  <button
                    type="button"
                    className="video-thumb-btn"
                    onClick={() => isCompleted && jumpToScene(idx)}
                    style={{ cursor: isCompleted ? 'pointer' : 'default' }}
                    aria-label={isCompleted ? `Jump to scene ${sc.scene_number}: ${sc.title}` : sc.title}
                  >
                    <div className="thumb-wrap">
                      {sc.preview_url ? (
                        <img src={`${sc.preview_url}?v=${job.updated_at}`} alt={sc.title} loading="lazy" />
                      ) : state === 'rendering' ? (
                        <div className="skeleton" style={{ width: '100%', height: '100%' }} />
                      ) : (
                        <Film size={20} color="#666669" />
                      )}
                      {showStatus && (
                        <span className="thumb-status">
                          {state === 'narrating' ? 'Voicing' : state === 'rendering' ? 'Rendering' : 'Pending'}
                        </span>
                      )}
                      <span className="thumb-dur">
                        {formatDuration(sc.actual_duration_seconds ?? sc.duration_seconds)}
                      </span>
                    </div>
                  </button>
                  <h3 className="tile-title">
                    {sc.scene_number}. {sc.title}
                  </h3>
                  <p className="tile-excerpt">{sc.narration}</p>
                </article>
              );
            })}
          </div>
        </section>
      )}

      {/* Quality Checks */}
      {qa && (
        <section className="scenes-section">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
            <h2 className="section-heading" style={{ margin: 0 }}>
              Quality checks
            </h2>
            {job.contact_sheet_url && (
              <a className="btn-link" href={job.contact_sheet_url} target="_blank" rel="noreferrer">
                View contact sheet
              </a>
            )}
          </div>
          <div className="qa-list">
            {qa.checks.map((c) => (
              <div key={c.name} className="qa-row">
                {c.status === 'pass' ? (
                  <Check size={14} color="var(--ok)" style={{ flexShrink: 0 }} />
                ) : c.status === 'fail' ? (
                  <AlertCircle size={14} color="var(--err)" style={{ flexShrink: 0 }} />
                ) : (
                  <AlertTriangle size={14} color="var(--warn)" style={{ flexShrink: 0 }} />
                )}
                <span>
                  <strong style={{ color: 'var(--ink)', fontWeight: 500 }}>{c.name}:</strong> {c.detail}
                </span>
              </div>
            ))}
          </div>
          <p style={{ fontSize: 'var(--t-xs)', color: 'var(--ink-muted)', marginTop: 10 }}>
            {qa.manual_checks_note}
          </p>
        </section>
      )}
    </div>
  );
}
