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
  { key: 'lesson', label: 'Plan objectives, facts, and storyboard' },
  { key: 'voice', label: 'Generate sentence-tagged narration' },
  { key: 'visuals', label: 'Render 30 FPS scene visuals' },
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
      return 'Deterministically verified (math/quiz only)';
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
  const [predictionText, setPredictionText] = useState('');
  const [predictionRevealed, setPredictionRevealed] = useState(false);

  const [altLoading, setAltLoading] = useState(false);
  const [altExplain, setAltExplain] = useState<ExplainAnotherWayResult | null>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  const stageIdx = STAGE_INDEX[job.stage] ?? 0;
  const isCompleted = job.status === 'completed';
  const isFailed = job.status === 'failed';
  const isBlocked = job.status === 'blocked';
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
      setSavedMsg('Saved to Reviewed Library as Unapproved draft.');
    } catch (err) {
      setSavedMsg(err instanceof Error ? err.message : 'Could not save to library.');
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
            {lesson?.language && lesson.language !== 'en' ? ` · ${lesson.language.toUpperCase()} (pending native speaker review)` : ''}
            {lesson?.reviewed_by ? ` · Teacher approved by ${lesson.reviewed_by}` : ''}
          </p>
        </div>

        <div className="header-actions">
          {isCompleted && job.download_url && (
            <a className="btn-primary" href={job.download_url}>
              <Download size={15} />
              <span>Download MP4</span>
            </a>
          )}
          {isCompleted && lesson && (
            <button type="button" className="btn-secondary" onClick={handleSaveToLibrary}>
              <BookmarkPlus size={14} />
              <span>Save to library</span>
            </button>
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

      {savedMsg && (
        <p className="setting-hint" style={{ marginBottom: 14, color: 'var(--ok)', fontWeight: 500 }}>
          {savedMsg}
        </p>
      )}

      {/* Honest pre-playback warning if any scene failed factual/visual review even after retry */}
      {lesson?.playback_warning && (
        <div className="notice notice-err" role="alert" style={{ marginBottom: 18 }}>
          <AlertTriangle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>
            <strong>Review before sharing:</strong> {lesson.playback_warning}
          </div>
        </div>
      )}

      {lesson?.language_review_status && (
        <div className="notice" style={{ background: 'var(--warn-soft)', border: '1px solid rgba(133,82,9,0.25)', color: 'var(--warn)', marginBottom: 18 }}>
          <AlertTriangle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
          <span>Language status: {lesson.language_review_status}.</span>
        </div>
      )}

      {/* Progress */}
      {!isCompleted && (
        <section className="progress-panel">
          <div className="progress-top">
            <div className="progress-msg">
              {isBlocked
                ? 'Video blocked due to unresolved math error'
                : isFailed
                ? 'Generation failed'
                : job.message}
            </div>
            <div className="progress-pct" style={{ color: isFailed || isBlocked ? 'var(--err)' : 'var(--accent-text)' }}>
              {isBlocked ? 'BLOCKED' : `${job.progress}%`}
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

          {isBlocked && (
            <div className="notice notice-err" role="alert">
              <AlertTriangle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
              <div>
                <strong>Video export blocked:</strong> exact math check found unresolved error(s) after one rewrite.
                <ul style={{ margin: '6px 0 0', paddingLeft: 18 }}>
                  {(job.math_block_reasons && job.math_block_reasons.length > 0
                    ? job.math_block_reasons
                    : [job.error ?? 'Unresolved mathematical error.']
                  ).map((reason) => (
                    <li key={reason}>{reason}</li>
                  ))}
                </ul>
              </div>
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
              <span>{formatDuration(job.duration_seconds)} · {job.fps ?? 30} fps</span>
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

      {/* Predict-then-reveal interactive prompt (never shames a wrong guess!) */}
      {isCompleted && thinkScene && (
        <section className="progress-panel" style={{ marginTop: 24, marginBottom: 0 }}>
          <h2 className="section-heading">Predict what happens next</h2>
          <p className="step-desc" style={{ marginBottom: 10 }}>
            {thinkScene.narration}
          </p>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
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
              Reveal & continue
            </button>
          </div>
          {predictionRevealed && (
            <p className="setting-hint" style={{ marginTop: 10, color: 'var(--ok)' }}>
              Nice thinking! Let’s watch the next scene together to see how it works.
            </p>
          )}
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
                {lesson.accuracy_review.quiz_verification_status === 'deterministically_verified'
                  ? ' (Quiz checked by exact fractions.)'
                  : ''}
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
                <strong style={{ color: selectedOption === lesson.quick_check.correct_answer ? 'var(--ok)' : 'var(--warn)' }}>
                  {selectedOption === lesson.quick_check.correct_answer ? 'Correct. ' : 'Good try — here is the key idea: '}
                </strong>
                {lesson.quick_check.explanation}
              </p>
            )}

            <div style={{ marginTop: 16 }}>
              <button
                type="button"
                className="btn-secondary"
                onClick={handleExplainAnotherWay}
                disabled={altLoading}
              >
                {altLoading ? <Loader2 size={14} className="spin" /> : <Lightbulb size={14} />}
                <span>Explain it another way</span>
              </button>
              {altExplain && (
                <div className="alt-analogy">
                  <strong style={{ fontFamily: 'var(--font-display)' }}>{altExplain.analogy_title}</strong>
                  <p style={{ margin: '6px 0' }}>{altExplain.explanation}</p>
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
                  {sc.review_warning && (
                    <p className="setting-hint" style={{ color: 'var(--err)' }}>
                      Warning: {sc.review_warning}
                    </p>
                  )}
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
