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
  { key: 'topic', label: 'Understand topic' },
  { key: 'lesson', label: 'Plan story' },
  { key: 'voice', label: 'Narration' },
  { key: 'visuals', label: 'Build visuals' },
  { key: 'render', label: 'Render & QA' },
];

const SPARK_STAGE_POSE: Record<string, string> = {
  queued: 'idle',
  connecting_ai: 'idle',
  planning: 'talk',
  reviewing: 'think',
  narration: 'talk',
  rendering: 'point',
  assembling: 'point',
  qa: 'think',
  completed: 'excited',
  error: 'think',
};

function formatAccuracyStatus(status: string | undefined): string {
  switch (status) {
    case 'deterministically_verified':
      return 'Deterministically verified';
    case 'cross_checked_local':
      return 'Cross-checked by local review';
    case 'passed':
      return 'Cross-checked by local review';
    default:
      return 'Needs manual verification';
  }
}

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
      <header className="view-header" style={{ alignItems: 'center' }}>
        <div style={{ minWidth: 0 }}>
          <button
            type="button"
            className="btn-secondary btn-icon-left"
            style={{ marginBottom: 12, minHeight: 36 }}
            onClick={onBack}
          >
            <ArrowLeft size={15} />
            <span>Back</span>
          </button>
          <h1 className="view-title">{lesson?.title ?? job.title}</h1>
          <p className="view-sub">
            {formatSubject(job.subject)}, age {job.age}, {job.model}
          </p>
        </div>

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {isCompleted && job.download_url && (
            <a className="btn-primary btn-icon-left" href={job.download_url}>
              <Download size={15} />
              <span>Download MP4</span>
            </a>
          )}
          <button
            type="button"
            className="btn-secondary btn-icon-left"
            onClick={() => onRegenerate(job)}
            disabled={job.status === 'running'}
          >
            <RotateCcw size={14} />
            <span>Regenerate</span>
          </button>
        </div>
      </header>

      {/* Active Production Progress */}
      {!isCompleted && (
        <section className="surface-block" style={{ marginBottom: 28 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 16 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 14, minWidth: 0 }}>
              <img
                src={`/captain_spark/${SPARK_STAGE_POSE[job.stage] ?? 'idle'}.png`}
                alt=""
                width={42}
                height={68}
                style={{ objectFit: 'contain', flexShrink: 0 }}
              />
              <div style={{ minWidth: 0 }}>
                <div style={{ fontSize: 'var(--t-md)', fontWeight: 600 }}>
                  {isFailed ? 'Render stopped' : job.message}
                </div>
                <div className="tabular" style={{ fontSize: 'var(--t-xs)', color: 'var(--ink-muted)', marginTop: 4 }}>
                  Elapsed {job.elapsed_seconds.toFixed(1)}s
                </div>
              </div>
            </div>
            <div
              className="tabular"
              style={{
                fontFamily: 'var(--font-mono)',
                fontSize: 'var(--t-lg)',
                color: isFailed ? 'var(--err)' : 'var(--accent)',
              }}
            >
              {job.progress}%
            </div>
          </div>

          <div className="stage-track" role="progressbar" aria-valuenow={job.progress} aria-valuemin={0} aria-valuemax={100}>
            <div className="stage-fill" style={{ width: `${job.progress}%` }} />
          </div>

          <div className="stage-list">
            {STAGES.map((st, idx) => {
              const done = !isFailed && stageIdx > idx;
              const active = !isFailed && stageIdx === idx;
              return (
                <div key={st.key} className={`stage-cell ${done ? 'done' : active ? 'active' : ''}`}>
                  {done ? (
                    <Check size={14} />
                  ) : active ? (
                    <Loader2 size={14} className="spin" />
                  ) : (
                    <span className="tabular" style={{ fontFamily: 'var(--font-mono)' }}>
                      {idx + 1}
                    </span>
                  )}
                  <span>{st.label}</span>
                </div>
              );
            })}
          </div>

          {job.logs.length > 0 && (
            <div className="log-line">
              <span className="tabular">[{job.logs[job.logs.length - 1].time}]</span>
              <span>{job.logs[job.logs.length - 1].message}</span>
            </div>
          )}

          {isFailed && job.error && (
            <div className="notice notice-err" role="alert">
              <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
              <div>{job.error}</div>
            </div>
          )}
        </section>
      )}

      {/* Screening Room Stage */}
      {isCompleted && job.video_url && (
        <section className="screening-layout">
          <div className="player-frame">
            <video
              ref={videoRef}
              src={job.video_url}
              controls
              preload="metadata"
              playsInline
              poster={job.thumbnail_url ?? undefined}
              onTimeUpdate={handleTimeUpdate}
            />
            <div className="player-meta tabular">
              <span>{formatDuration(job.duration_seconds)} · 1280×720 H.264</span>
              <span>{job.audio_mode ?? 'No audio'}</span>
              <span>{formatBytes(job.video_size_bytes)}</span>
            </div>
          </div>

          <div>
            <h2 className="kicker">Chapters</h2>
            <div className="chapter-rail">
              {(lesson?.scenes ?? []).map((sc, idx) => (
                <button
                  key={sc.scene_number}
                  type="button"
                  className={`chapter-row ${activeScene === idx ? 'current' : ''}`}
                  onClick={() => jumpToScene(idx)}
                >
                  <span className="chapter-num">{String(sc.scene_number).padStart(2, '0')}</span>
                  <span style={{ minWidth: 0 }}>
                    <span className="chapter-title" style={{ display: 'block' }}>
                      {sc.title}
                    </span>
                    <span className="chapter-sub">{sc.scene_type}</span>
                  </span>
                  <span className="chapter-dur">
                    {formatDuration(sc.actual_duration_seconds ?? sc.duration_seconds)}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </section>
      )}

      {/* Summary, Accuracy Notes & Quick Check */}
      {lesson && (
        <section className="notes-split">
          <div>
            <h2 className="kicker">Lesson summary</h2>
            <p style={{ fontSize: 'var(--t-sm)', lineHeight: 1.6, color: 'var(--ink-secondary)', marginTop: 0 }}>
              {lesson.story_arc}
            </p>
            {lesson.running_example && (
              <p style={{ fontSize: 'var(--t-sm)', color: 'var(--ink)', margin: '10px 0 0' }}>
                <span style={{ color: 'var(--ink-muted)' }}>Running example: </span>
                {lesson.running_example}
              </p>
            )}
            <ul style={{ margin: '16px 0 0', paddingLeft: 18, color: 'var(--ink-secondary)', fontSize: 'var(--t-sm)', lineHeight: 1.65 }}>
              {lesson.learning_objectives.map((obj) => (
                <li key={obj}>{obj}</li>
              ))}
            </ul>
            {lesson.accuracy_review && (
              <div style={{ marginTop: 14, fontSize: 'var(--t-xs)', color: 'var(--ink-muted)', lineHeight: 1.55 }}>
                <strong>Accuracy status:</strong> {formatAccuracyStatus(lesson.accuracy_review.status)}
                {lesson.accuracy_review.caveats.length > 0 ? `. ${lesson.accuracy_review.caveats.join(' ')}` : ''}
              </div>
            )}
          </div>

          <div>
            <h2 className="kicker">Quick check</h2>
            <p style={{ fontSize: 'var(--t-sm)', fontWeight: 600, marginTop: 0, lineHeight: 1.45 }}>
              {lesson.quick_check.question}
            </p>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {lesson.quick_check.options.map((opt, idx) => {
                const isSelected = selectedOption === opt;
                const isCorrect = opt === lesson.quick_check.correct_answer;
                const cls =
                  selectedOption === null
                    ? 'quiz-choice'
                    : isCorrect
                    ? 'quiz-choice correct'
                    : isSelected
                    ? 'quiz-choice wrong'
                    : 'quiz-choice';
                return (
                  <button
                    key={opt}
                    type="button"
                    className={cls}
                    onClick={() => setSelectedOption(opt)}
                  >
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: 'var(--t-xs)', color: 'var(--ink-muted)' }}>
                      {String.fromCharCode(65 + idx)}
                    </span>
                    <span>{opt}</span>
                  </button>
                );
              })}
            </div>
            {selectedOption !== null && (
              <p style={{ fontSize: 'var(--t-xs)', lineHeight: 1.55, color: 'var(--ink-secondary)', marginTop: 12 }}>
                <strong style={{ color: selectedOption === lesson.quick_check.correct_answer ? 'var(--ok)' : 'var(--err)' }}>
                  {selectedOption === lesson.quick_check.correct_answer ? 'Correct. ' : 'Not quite. '}
                </strong>
                {lesson.quick_check.explanation}
              </p>
            )}
          </div>
        </section>
      )}

      {/* Scene Contact Sheet */}
      {lesson && (
        <section style={{ marginTop: 40, paddingTop: 32, borderTop: '1px solid var(--line)' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', flexWrap: 'wrap', gap: 12 }}>
            <h2 className="kicker">Contact sheet, {lesson.scenes.length} scenes</h2>
            <span style={{ fontSize: 'var(--t-xs)', color: 'var(--ink-muted)' }}>
              Visuals: {job.visual_source ?? 'Procedural 2D/2.5D motion engine (local)'}
            </span>
          </div>

          <div className="contact-grid">
            {lesson.scenes.map((sc, idx) => {
              const state = job.scene_states?.[String(sc.scene_number)] ?? (isCompleted ? 'done' : 'pending');
              const showState = state !== 'done';
              return (
                <article key={sc.scene_number} className="frame-tile">
                  <div className="frame-thumb">
                    {sc.preview_url ? (
                      <img src={`${sc.preview_url}?v=${job.updated_at}`} alt={sc.title} loading="lazy" />
                    ) : state === 'rendering' ? (
                      <div className="skeleton" style={{ width: '100%', height: '100%' }} />
                    ) : (
                      <Film size={20} color="#6d685f" />
                    )}
                    <span className="frame-code">{String(sc.scene_number).padStart(2, '0')}</span>
                    {showState && (
                      <span className="frame-flag">
                        {state === 'narrating' ? 'Voicing' : state === 'rendering' ? 'Rendering' : 'Pending'}
                      </span>
                    )}
                  </div>
                  <h3 className="frame-title">{sc.title}</h3>
                  <p className="frame-copy">{sc.purpose}</p>
                  <p className="frame-copy" style={{ color: 'var(--ink-muted)' }}>
                    “{sc.narration.length > 125 ? sc.narration.slice(0, 122).trimEnd() + '…' : sc.narration}”
                  </p>
                  <div className="frame-foot">
                    <span>{sc.scene_type} · {sc.visual_motif.replace(/_/g, ' ')}</span>
                    <button
                      type="button"
                      onClick={() => jumpToScene(idx)}
                      disabled={!isCompleted}
                      style={{
                        border: 'none',
                        background: 'transparent',
                        color: isCompleted ? 'var(--accent)' : 'var(--ink-muted)',
                        fontFamily: 'var(--font-mono)',
                        fontSize: 'var(--t-xs)',
                        padding: 0,
                        cursor: isCompleted ? 'pointer' : 'default',
                      }}
                    >
                      {formatDuration(sc.actual_duration_seconds ?? sc.duration_seconds)}
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        </section>
      )}

      {/* Automated Quality Report */}
      {qa && (
        <section style={{ marginTop: 40, paddingTop: 32, borderTop: '1px solid var(--line)' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', flexWrap: 'wrap', gap: 12, marginBottom: 12 }}>
            <h2 className="kicker" style={{ margin: 0 }}>
              Automated quality report ({qa.overall_status})
            </h2>
            {job.contact_sheet_url && (
              <a className="btn-secondary" style={{ minHeight: 34, fontSize: 'var(--t-xs)' }} href={job.contact_sheet_url} target="_blank" rel="noreferrer">
                Open contact sheet PNG
              </a>
            )}
          </div>
          <div className="qa-grid">
            {qa.checks.map((c) => (
              <div key={c.name} className="qa-item" title={c.detail}>
                {c.status === 'pass' ? (
                  <Check size={14} color="var(--ok)" style={{ flexShrink: 0 }} />
                ) : c.status === 'fail' ? (
                  <AlertCircle size={14} color="var(--err)" style={{ flexShrink: 0 }} />
                ) : (
                  <AlertTriangle size={14} color="var(--warn)" style={{ flexShrink: 0 }} />
                )}
                <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {c.name}: {c.detail}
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
