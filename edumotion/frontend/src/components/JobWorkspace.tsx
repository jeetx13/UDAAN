import { useRef, useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  Clock,
  Download,
  Film,
  Loader2,
  Mic,
  Play,
  RefreshCw,
  Sparkles,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { formatBytes, formatDuration, formatSubject } from '../api';
import type { VideoJob } from '../types';

interface JobWorkspaceProps {
  job: VideoJob;
  onBack: () => void;
  onRegenerate: (job: VideoJob) => void;
}

const PIPELINE_STEPS: Array<{ key: string; label: string; stages: string[] }> = [
  { key: 'ai', label: 'Connect AI', stages: ['queued', 'connecting_ai'] },
  { key: 'plan', label: 'Plan Scenes', stages: ['planning'] },
  { key: 'tts', label: 'Narration', stages: ['narration'] },
  { key: 'render', label: 'Animate', stages: ['rendering'] },
  { key: 'export', label: 'Export MP4', stages: ['assembling', 'completed'] },
];

const STAGE_ORDER: Record<string, number> = {
  queued: 0,
  connecting_ai: 0,
  planning: 1,
  narration: 2,
  rendering: 3,
  assembling: 4,
  completed: 5,
  error: -1,
};

export function JobWorkspace({ job, onBack, onRegenerate }: JobWorkspaceProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [selectedOption, setSelectedOption] = useState<string | null>(null);

  const currentIdx = STAGE_ORDER[job.stage] ?? 0;
  const isCompleted = job.status === 'completed';
  const isFailed = job.status === 'failed';
  const lesson = job.lesson;

  const jumpToScene = (sceneIndex: number) => {
    const vid = videoRef.current;
    if (!vid || !lesson) return;
    let offset = 0;
    for (let i = 0; i < sceneIndex; i++) {
      offset += lesson.scenes[i].actual_duration_seconds ?? lesson.scenes[i].duration_seconds;
    }
    vid.currentTime = Math.max(0, offset + 0.05);
    vid.play().catch(() => {});
  };

  return (
    <div className="view-fade">
      <div className="page-header" style={{ alignItems: 'center' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
          <button type="button" className="btn-secondary" onClick={onBack}>
            <ArrowLeft size={16} /> Back
          </button>
          <div>
            <h1 className="page-title" style={{ fontSize: '1.65rem' }}>
              {lesson?.title ?? job.title}
            </h1>
            <p className="page-subtitle">
              Topic: {job.topic} · Age {job.age} · {formatSubject(job.subject)}
            </p>
          </div>
        </div>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          {isCompleted && job.download_url && (
            <a className="btn-primary" style={{ minHeight: 42, padding: '0 18px', fontSize: '0.88rem' }} href={job.download_url}>
              <Download size={16} /> Download MP4
            </a>
          )}
          <button type="button" className="btn-secondary" onClick={() => onRegenerate(job)} disabled={job.status === 'running'}>
            <RefreshCw size={15} /> Regenerate
          </button>
        </div>
      </div>

      {/* Live pipeline progress card */}
      {!isCompleted && (
        <div className="panel" style={{ marginBottom: 24 }}>
          <div className="pipeline-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
              {isFailed ? (
                <AlertTriangle size={22} color="#f43f5e" />
              ) : (
                <Loader2 size={22} className="spin" color="#22d3ee" />
              )}
              <div>
                <div style={{ fontFamily: 'var(--font-display)', fontWeight: 600, fontSize: '1.08rem' }}>
                  {isFailed ? 'Generation Failed' : job.message}
                </div>
                <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginTop: 2 }}>
                  Elapsed: {job.elapsed_seconds.toFixed(1)}s · Local model: {job.model}
                </div>
              </div>
            </div>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.25rem', fontWeight: 600, color: isFailed ? '#fda4af' : 'var(--cyan)' }}>
              {job.progress}%
            </div>
          </div>

          <div className="progress-track">
            <div className="progress-fill" style={{ width: `${job.progress}%` }} />
          </div>

          <div className="stepper">
            {PIPELINE_STEPS.map((step, idx) => {
              const done = !isFailed && currentIdx > idx;
              const active = !isFailed && currentIdx === idx;
              return (
                <div
                  key={step.key}
                  className={`step-pill ${done ? 'done' : active ? 'active' : ''}`}
                >
                  {done ? (
                    <CheckCircle2 size={15} />
                  ) : active ? (
                    <Loader2 size={15} className="spin" />
                  ) : (
                    <span style={{ width: 15, textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.72rem' }}>
                      {idx + 1}
                    </span>
                  )}
                  <span>{step.label}</span>
                </div>
              );
            })}
          </div>

          {job.logs.length > 0 && (
            <div className="log-strip">
              <Sparkles size={13} color="#6366f1" />
              <span style={{ color: 'var(--text-muted)' }}>[{job.logs[job.logs.length - 1].time}]</span>
              <span>{job.logs[job.logs.length - 1].message}</span>
            </div>
          )}

          {isFailed && job.error && (
            <div className="error-banner" style={{ marginBottom: 0 }}>
              <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
              <div>
                <strong>Error details:</strong> {job.error}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Video Result Player + Scene Jump Rail */}
      {isCompleted && job.video_url && (
        <div className="result-grid" style={{ marginBottom: 28 }}>
          <div className="video-stage">
            <video
              ref={videoRef}
              src={job.video_url}
              controls
              preload="metadata"
              playsInline
              poster={job.thumbnail_url ?? undefined}
            />
            <div className="video-meta-bar">
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                <span className="meta-chip accent">
                  <Film size={12} /> 1280×720 H.264 MP4
                </span>
                <span className="meta-chip">
                  <Clock size={12} /> {formatDuration(job.duration_seconds)}
                </span>
                <span className="meta-chip">
                  {job.has_audio ? <Volume2 size={12} /> : <VolumeX size={12} />}
                  {job.audio_mode ?? 'Video ready'}
                </span>
                <span className="meta-chip">{formatBytes(job.video_size_bytes)}</span>
              </div>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                Built in {job.elapsed_seconds.toFixed(1)}s
              </span>
            </div>
          </div>

          <div className="panel" style={{ padding: 18 }}>
            <div className="section-label" style={{ marginBottom: 12 }}>
              <Play size={12} /> Chapters / Jump to Scene
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, maxHeight: 370, overflowY: 'auto' }}>
              {(lesson?.scenes ?? []).map((sc, idx) => (
                <button
                  key={sc.scene_number}
                  type="button"
                  onClick={() => jumpToScene(idx)}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 10,
                    width: '100%',
                    padding: '10px 12px',
                    borderRadius: 11,
                    background: 'rgba(255,255,255,0.03)',
                    border: '1px solid var(--border)',
                    color: 'var(--text-primary)',
                    cursor: 'pointer',
                    textAlign: 'left',
                    transition: 'border-color 0.15s, background 0.15s',
                  }}
                >
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--cyan)', width: 22 }}>
                    0{sc.scene_number}
                  </span>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontSize: '0.86rem', fontWeight: 600, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                      {sc.title}
                    </div>
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', textTransform: 'capitalize' }}>
                      {sc.scene_type} · {sc.visual_motif.replace(/_/g, ' ')}
                    </div>
                  </div>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.72rem', color: 'var(--text-secondary)' }}>
                    {formatDuration(sc.actual_duration_seconds ?? sc.duration_seconds)}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Lesson Overview + Interactive Quick Check Quiz */}
      {lesson && (
        <div className="result-grid" style={{ marginBottom: 26 }}>
          <div className="panel">
            <div className="section-label">
              <BookOpen size={13} /> Generated Lesson Overview
            </div>
            <p style={{ fontSize: '0.94rem', lineHeight: 1.6, color: 'var(--text-secondary)', marginTop: 0 }}>
              {lesson.story_arc}
            </p>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, margin: '14px 0 18px' }}>
              {lesson.key_concepts.map((c) => (
                <span key={c} className="meta-chip accent">
                  {c}
                </span>
              ))}
            </div>
            <div style={{ display: 'grid', gap: 8 }}>
              <div style={{ fontSize: '0.78rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                Learning Objectives
              </div>
              {lesson.learning_objectives.map((obj) => (
                <div key={obj} style={{ display: 'flex', gap: 8, fontSize: '0.87rem', color: 'var(--text-secondary)' }}>
                  <CheckCircle2 size={15} color="#10b981" style={{ flexShrink: 0, marginTop: 3 }} />
                  <span>{obj}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="panel">
            <div className="section-label">
              <Sparkles size={13} /> Interactive Quick Check
            </div>
            <p style={{ fontSize: '0.96rem', fontWeight: 600, marginTop: 0, lineHeight: 1.45 }}>
              {lesson.quick_check.question}
            </p>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 9 }}>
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
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', opacity: 0.75 }}>
                      {String.fromCharCode(65 + idx)}.
                    </span>
                    <span>{opt}</span>
                  </button>
                );
              })}
            </div>
            {selectedOption !== null && (
              <div
                style={{
                  marginTop: 14,
                  padding: '12px 14px',
                  borderRadius: 11,
                  background: 'rgba(255,255,255,0.04)',
                  border: '1px solid var(--border)',
                  fontSize: '0.84rem',
                  lineHeight: 1.5,
                  color: 'var(--text-secondary)',
                }}
              >
                <strong style={{ color: selectedOption === lesson.quick_check.correct_answer ? '#6ee7b7' : '#fda4af' }}>
                  {selectedOption === lesson.quick_check.correct_answer ? 'Correct! ' : 'Good try! '}
                </strong>
                {lesson.quick_check.explanation}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Scene-by-Scene Cards */}
      {lesson && (
        <div>
          <div className="section-label">
            <Film size={13} /> Scene-by-Scene Storyboard ({lesson.scenes.length} Scenes)
          </div>
          <div className="scenes-grid">
            {lesson.scenes.map((sc) => {
              const state = job.scene_states?.[String(sc.scene_number)] ?? (isCompleted ? 'done' : 'pending');
              const stateColor =
                state === 'done'
                  ? '#6ee7b7'
                  : state === 'rendering' || state === 'narrating'
                  ? '#38bdf8'
                  : 'var(--text-muted)';
              return (
                <article key={sc.scene_number} className="scene-card">
                  <div className="scene-preview">
                    {sc.preview_url ? (
                      <img src={`${sc.preview_url}?v=${job.updated_at}`} alt={sc.title} />
                    ) : (
                      <div style={{ textAlign: 'center', color: 'var(--text-muted)', padding: 16 }}>
                        {state === 'rendering' ? (
                          <Loader2 size={24} className="spin" color="#22d3ee" />
                        ) : (
                          <Film size={24} opacity={0.5} />
                        )}
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', marginTop: 8 }}>
                          {sc.visual_motif.replace(/_/g, ' ')}
                        </div>
                      </div>
                    )}
                    <span className="scene-badge-float">
                      Scene {sc.scene_number} · {sc.scene_type}
                    </span>
                    <span className="scene-state-float" style={{ color: stateColor }}>
                      {state === 'done' ? 'Rendered' : state === 'narrating' ? 'Voicing…' : state === 'rendering' ? 'Animating…' : 'Queued'}
                    </span>
                  </div>
                  <div className="scene-body">
                    <h3 className="scene-title">{sc.title}</h3>
                    <p className="scene-narration">“{sc.narration}”</p>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: 4 }}>
                      <strong>Visual:</strong> {sc.visual_description}
                    </div>
                    <div className="scene-footer">
                      <span>{sc.visual_motif.replace(/_/g, ' ')}</span>
                      <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                        {sc.has_audio ? <Mic size={11} /> : null}
                        {Math.round(sc.actual_duration_seconds ?? sc.duration_seconds)}s
                      </span>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
