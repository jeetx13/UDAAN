import { useRef, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  BookmarkPlus,
  Check,
  Download,
  Film,
  Lightbulb,
  Loader2,
  RotateCcw,
} from 'lucide-react';
import { api, formatBytes, formatDuration, formatSubject } from '../api';
import type { ExplainAnotherWayResult, VideoJob } from '../types';

interface JobWorkspaceProps {
  job: VideoJob;
  onBack: () => void;
  onRegenerate: (job: VideoJob) => void;
}

const STAGES: Array<{ key: string; label: string }> = [
  { key: 'topic', label: 'Connect to local model' },
  { key: 'lesson', label: 'Plan & verify math/facts' },
  { key: 'voice', label: 'Synthesise narration' },
  { key: 'visuals', label: 'Render 30 FPS scenes' },
  { key: 'render', label: 'Export MP4 & QA' },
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
  blocked: 1,
  error: -1,
};

function formatAccuracyStatus(status: string | undefined): string {
  switch (status) {
    case 'deterministically_verified':
      return 'Deterministically verified (math/quiz only)';
    case 'cross_checked_local':
    case 'passed':
      return 'Cross-checked by local review';
    case 'blocked_math_error':
      return 'Blocked — unresolved math error';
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
  const [predictionText, setPredictionText] = useState('');
  const [predictionRevealed, setPredictionRevealed] = useState(false);

  const [altLoading, setAltLoading] = useState(false);
  const [altExplain, setAltExplain] = useState<ExplainAnotherWayResult | null>(null);
  const [qaOpen, setQaOpen] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [savedOk, setSavedOk] = useState(true);

  const stageIdx = STAGE_INDEX[job.stage] ?? 0;
  const isCompleted = job.status === 'completed';
  const isFailed = job.status === 'failed';
  const isBlocked = job.status === 'blocked';
  const isRunning = job.status === 'running';
  const lesson = job.lesson;
  const qa = job.qa_report;
  const thinkScene = lesson?.scenes.find((s) => s.scene_type === 'think' || s.visual_motif === 'thinking_pause');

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

  const handleExplainAnotherWay = async () => {
    if (!lesson) return;
    setAltLoading(true);
    try {
      const res = await api.explainAnotherWay({
        topic: lesson.topic,
        previous_motif: lesson.scenes[1]?.visual_motif ?? 'flow_network',
        age: lesson.target_age,
        model: job.model,
      });
      setAltExplain(res);
    } catch (err) {
      setSavedOk(false);
      setSavedMsg(err instanceof Error ? err.message : 'Could not load alternate explanation.');
    } finally {
      setAltLoading(false);
    }
  };

  const handleSaveToLibrary = async () => {
    if (!lesson) return;
    try {
      await api.saveLibrary({
        lesson,
        age_group: job.age_group || lesson.age_group || '11-15',
        language: job.language || lesson.language || 'en',
      });
      setSavedOk(true);
      setSavedMsg('Saved to Reviewed Library as an Unapproved draft.');
    } catch (err) {
      setSavedOk(false);
      setSavedMsg(err instanceof Error ? err.message : 'Could not save to library.');
    }
  };

  return (
    <div className="page-container">
      <div>
        <button type="button" className="btn-link" onClick={onBack} style={{ marginBottom: 12 }}>
          <ArrowLeft size={16} />
          <span>Back to My Videos</span>
        </button>

        <header className="page-header" style={{ alignItems: 'flex-start' }}>
          <div style={{ minWidth: 0 }}>
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8, marginBottom: 8 }}>
              <span className={`badge badge-${job.subject || 'general'}`}>{formatSubject(job.subject)}</span>
              <span className="badge badge-neutral">Age {job.age}</span>
              {isBlocked && <span className="badge badge-err">Blocked (math)</span>}
              {isFailed && <span className="badge badge-err">Failed</span>}
              {isCompleted && <span className="badge badge-ok">Ready to watch</span>}
              {lesson?.reviewed_by && <span className="badge badge-ok">Approved by {lesson.reviewed_by}</span>}
            </div>
            <h1 className="page-title">{lesson?.title ?? job.title}</h1>
            <p className="page-sub">
              Model: <strong>{job.model}</strong>
              {lesson?.language && lesson.language !== 'en'
                ? ` · ${lesson.language.toUpperCase()} (pending native speaker review)`
                : ''}
            </p>
          </div>

          <div className="header-actions">
            {isCompleted && job.download_url && (
              <a className="btn-primary" href={job.download_url}>
                <Download size={16} />
                <span>Download MP4</span>
              </a>
            )}
            {isCompleted && lesson && (
              <button type="button" className="btn-secondary" onClick={handleSaveToLibrary}>
                <BookmarkPlus size={16} />
                <span>Save to library</span>
              </button>
            )}
            <button
              type="button"
              className="btn-secondary"
              onClick={() => onRegenerate(job)}
              disabled={isRunning}
            >
              <RotateCcw size={16} />
              <span>Regenerate</span>
            </button>
          </div>
        </header>
      </div>

      {savedMsg && (
        <div className={`notice ${savedOk ? 'notice-ok' : 'notice-err'}`} role={savedOk ? 'status' : 'alert'}>
          {savedOk ? <Check size={16} style={{ flexShrink: 0, marginTop: 2 }} /> : <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 2 }} />}
          <span>{savedMsg}</span>
        </div>
      )}

      {lesson?.playback_warning && !isBlocked && (
        <div className="notice notice-err" role="alert">
          <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 1 }} />
          <div>
            <strong>Review before sharing:</strong> {lesson.playback_warning}
          </div>
        </div>
      )}

      {lesson?.language_review_status && (
        <div className="notice notice-warn">
          <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 1 }} />
          <span>Language status: {lesson.language_review_status}.</span>
        </div>
      )}

      {/* Progress / Blocked / Error Card */}
      {!isCompleted && (
        <section className="card">
          <div className="progress-top">
            <div className="progress-msg">
              {isBlocked
                ? 'Video blocked due to unresolved math error'
                : isFailed
                ? 'Generation interrupted'
                : job.message}
            </div>
            <div className={`progress-pct${isFailed || isBlocked ? ' err' : ''}`}>
              {isBlocked ? 'Blocked' : isFailed ? 'Error' : `${job.progress}%`}
            </div>
          </div>

          <div
            className="progress-bar"
            role="progressbar"
            aria-valuenow={isBlocked ? 100 : job.progress}
            aria-valuemin={0}
            aria-valuemax={100}
          >
            <div
              className={`progress-fill${isFailed || isBlocked ? ' err' : ''}`}
              style={{ width: `${isBlocked ? 100 : Math.max(4, job.progress)}%` }}
            />
          </div>

          <div className="stage-steps">
            {STAGES.map((st, idx) => {
              const done = !isFailed && !isBlocked && stageIdx > idx;
              const active = isRunning && stageIdx === idx;
              const stopped = (isBlocked && stageIdx === idx) || (isFailed && idx === Math.max(0, stageIdx));
              const cls = done ? 'done' : stopped ? 'err' : active ? 'active' : '';
              return (
                <div key={st.key} className={`stage-row ${cls}`}>
                  {done ? (
                    <Check size={16} style={{ flexShrink: 0 }} />
                  ) : stopped ? (
                    <AlertTriangle size={16} style={{ flexShrink: 0 }} />
                  ) : active ? (
                    <Loader2 size={16} className="spin" style={{ flexShrink: 0 }} />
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
            {!isBlocked && job.logs.length > 0 ? ` — ${job.logs[job.logs.length - 1].message}` : ''}
          </div>

          {isBlocked && (
            <div className="notice notice-err" role="alert" style={{ marginTop: 16 }}>
              <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
              <div>
                <strong>Video export blocked.</strong> Exact fraction checking found unresolved error(s) even after one rewrite, so no MP4 was created.
                <ul style={{ margin: '8px 0 0', paddingLeft: 18 }}>
                  {(job.math_block_reasons && job.math_block_reasons.length > 0
                    ? job.math_block_reasons
                    : [job.error ?? 'Unresolved mathematical error.']
                  ).map((reason) => (
                    <li key={reason} style={{ marginBottom: 4 }}>{reason}</li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {isFailed && job.error && (
            <div className="notice notice-err" role="alert" style={{ marginTop: 16 }}>
              <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
              <span>{job.error}</span>
            </div>
          )}
        </section>
      )}

      {/* Screening Room */}
      {isCompleted && job.video_url && (
        <section className="screening-room" aria-label="Video player">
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
              <span>{formatDuration(job.duration_seconds)} · {job.fps ?? 30} fps</span>
              <span>{job.audio_mode ?? 'No audio'}</span>
              <span>{formatBytes(job.video_size_bytes)}</span>
            </div>
          </div>

          <div>
            <h2 className="section-heading-dark">Chapters</h2>
            <div className="chapter-list">
              {(lesson?.scenes ?? []).map((sc, idx) => (
                <button
                  key={sc.scene_number}
                  type="button"
                  className={`chapter-item${activeScene === idx ? ' current' : ''}`}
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

      {/* Predict-then-reveal */}
      {isCompleted && thinkScene && (
        <section className="card">
          <h2 className="section-heading">Predict what happens next</h2>
          <p style={{ margin: '0 0 12px', color: 'var(--ink-body)' }}>{thinkScene.narration}</p>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
            <input
              type="text"
              className="field-input"
              style={{ flex: 1, minWidth: 220 }}
              placeholder="Write your best guess (any guess is great!)"
              value={predictionText}
              onChange={(e) => setPredictionText(e.target.value)}
            />
            <button
              type="button"
              className="btn-primary"
              onClick={() => {
                setPredictionRevealed(true);
                const idx = lesson?.scenes.findIndex((s) => s.scene_number === thinkScene.scene_number) ?? -1;
                if (idx >= 0 && idx + 1 < (lesson?.scenes.length ?? 0)) {
                  jumpToScene(idx + 1);
                }
              }}
            >
              Reveal &amp; continue
            </button>
          </div>
          {predictionRevealed && (
            <div className="notice notice-ok" style={{ marginTop: 12 }}>
              <Check size={16} style={{ flexShrink: 0, marginTop: 2 }} />
              <span>Nice thinking! Watch the next scene to compare your idea with what happens.</span>
            </div>
          )}
        </section>
      )}

      {/* Overview & Quiz (hidden for blocked lessons) */}
      {lesson && !isBlocked && (
        <section className="lesson-notes">
          <div className="card">
            <h2 className="section-heading">Lesson overview</h2>
            <p style={{ margin: '0 0 16px' }}>{lesson.story_arc}</p>
            <ul style={{ margin: 0, paddingLeft: 20, display: 'flex', flexDirection: 'column', gap: 8 }}>
              {lesson.learning_objectives.map((obj) => (
                <li key={obj}>{obj}</li>
              ))}
            </ul>
            {lesson.accuracy_review && (
              <p className="helper-text" style={{ marginTop: 16 }}>
                <strong>Accuracy:</strong> {formatAccuracyStatus(lesson.accuracy_review.status)}
                {lesson.accuracy_review.quiz_verification_status === 'deterministically_verified'
                  ? ' (Quiz checked by exact fractions.)'
                  : ''}
                {lesson.accuracy_review.caveats.length > 0
                  ? ` · ${lesson.accuracy_review.caveats.map(cleanDisplayText).join(' ')}`
                  : ''}
              </p>
            )}
          </div>

          <div className="card">
            <h2 className="section-heading">Quick check</h2>
            <p style={{ margin: 0, color: 'var(--navy)', fontWeight: 600 }}>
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
                    <span className="quiz-letter">{String.fromCharCode(65 + idx)}</span>
                    <span>{opt}</span>
                  </button>
                );
              })}
            </div>
            {selectedOption !== null && (
              <div
                className={`notice ${selectedOption === lesson.quick_check.correct_answer ? 'notice-ok' : 'notice-warn'}`}
                style={{ marginTop: 12 }}
              >
                <span>
                  <strong>
                    {selectedOption === lesson.quick_check.correct_answer
                      ? 'Correct! '
                      : 'Good try — here is the key idea: '}
                  </strong>
                  {lesson.quick_check.explanation}
                </span>
              </div>
            )}

            <div style={{ marginTop: 16 }}>
              <button
                type="button"
                className="btn-secondary"
                onClick={handleExplainAnotherWay}
                disabled={altLoading}
              >
                {altLoading ? <Loader2 size={16} className="spin" /> : <Lightbulb size={16} />}
                <span>Explain it another way</span>
              </button>
              {altExplain && (
                <div className="alt-analogy">
                  <div className="card-title">{altExplain.analogy_title}</div>
                  <p style={{ margin: '6px 0 0' }}>{altExplain.explanation}</p>
                  <div className="alt-steps">
                    {altExplain.visual_labels.map((lbl, i) => (
                      <span key={lbl} className="alt-chip">
                        {i + 1}. {lbl}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </section>
      )}

      {/* Scene Cards (hidden for blocked lessons) */}
      {lesson && !isBlocked && (
        <section>
          <h2 className="section-heading">Scenes ({lesson.scenes.length})</h2>
          <div className="scenes-grid">
            {lesson.scenes.map((sc, idx) => {
              const rawState = job.scene_states?.[String(sc.scene_number)];
              const state = isBlocked ? 'blocked' : rawState ?? (isCompleted ? 'done' : 'pending');
              return (
                <article key={sc.scene_number} className="scene-card">
                  <button
                    type="button"
                    className="video-thumb-btn"
                    onClick={() => isCompleted && jumpToScene(idx)}
                    style={{ cursor: isCompleted ? 'pointer' : 'default' }}
                    aria-label={isCompleted ? `Jump to scene ${sc.scene_number}: ${sc.title}` : sc.title}
                  >
                    <div className={`thumb-wrap${isBlocked ? ' is-blocked' : ''}`}>
                      {sc.preview_url ? (
                        <img src={`${sc.preview_url}?v=${job.updated_at}`} alt={sc.title} decoding="sync" />
                      ) : state === 'rendering' ? (
                        <div className="skeleton" style={{ width: '100%', height: '100%' }} />
                      ) : (
                        <Film size={24} color={isBlocked ? 'var(--err)' : 'var(--navy-ink-subtle)'} />
                      )}
                      {state !== 'done' && (
                        <span className={`badge thumb-status ${isBlocked ? 'badge-err' : 'badge-neutral'}`}>
                          {isBlocked
                            ? 'Not rendered'
                            : state === 'narrating'
                            ? 'Voicing'
                            : state === 'rendering'
                            ? 'Rendering'
                            : 'Pending'}
                        </span>
                      )}
                      <span className="thumb-dur">
                        {formatDuration(sc.actual_duration_seconds ?? sc.duration_seconds)}
                      </span>
                    </div>
                  </button>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 8 }}>
                    <h3 className="card-title">
                      {sc.scene_number}. {sc.title}
                    </h3>
                  </div>
                  <p className="tile-excerpt">{sc.narration}</p>
                  {sc.review_warning && (
                    <div className="notice notice-err" style={{ padding: 10 }}>
                      <AlertCircle size={15} style={{ flexShrink: 0, marginTop: 2 }} />
                      <span>{sc.review_warning}</span>
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        </section>
      )}

      {/* QA Results (collapsed by default) */}
      {qa && (
        <section className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
            <button
              type="button"
              className="qa-collapse-btn"
              aria-expanded={qaOpen}
              onClick={() => setQaOpen((v) => !v)}
            >
              <h2 className="section-heading" style={{ margin: 0 }}>Quality checks</h2>
              <span className={`badge ${qa.overall_status === 'fail' ? 'badge-err' : qa.overall_status === 'warn' ? 'badge-warn' : 'badge-ok'}`}>
                {qa.overall_status === 'fail' ? 'Issues found' : qa.overall_status === 'warn' ? 'Warnings' : `${qa.checks.length} passed`}
              </span>
              <span className="helper-text" style={{ fontSize: 'var(--t-xs)' }}>
                {qaOpen ? 'Hide details' : 'Show details'}
              </span>
            </button>
            {job.contact_sheet_url && (
              <a className="btn-secondary btn-sm" href={job.contact_sheet_url} target="_blank" rel="noreferrer">
                View contact sheet
              </a>
            )}
          </div>
          {qaOpen && (
            <div style={{ marginTop: 16 }}>
              <div className="qa-grid">
                {qa.checks.map((c) => (
                  <div key={c.name} className="qa-item">
                    {c.status === 'pass' ? (
                      <Check size={16} color="var(--ok)" style={{ flexShrink: 0, marginTop: 2 }} />
                    ) : c.status === 'fail' ? (
                      <AlertCircle size={16} color="var(--err)" style={{ flexShrink: 0, marginTop: 2 }} />
                    ) : (
                      <AlertTriangle size={16} color="var(--amber-dark-text)" style={{ flexShrink: 0, marginTop: 2 }} />
                    )}
                    <span>
                      <strong style={{ color: 'var(--navy)' }}>{c.name}:</strong> {c.detail}
                    </span>
                  </div>
                ))}
              </div>
              <p className="helper-text" style={{ marginTop: 12 }}>
                {qa.manual_checks_note}
              </p>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
