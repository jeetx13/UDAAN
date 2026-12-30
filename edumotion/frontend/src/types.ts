export type NavTab = 'create' | 'videos' | 'library' | 'how-it-works' | 'settings';

export type JobStatus = 'running' | 'completed' | 'failed' | 'blocked';

export type PipelineStage =
  | 'queued'
  | 'connecting_ai'
  | 'planning'
  | 'reviewing'
  | 'narration'
  | 'rendering'
  | 'assembling'
  | 'qa'
  | 'completed'
  | 'blocked'
  | 'error';

export type VoiceProfile = string;

export interface AgeProfile {
  id: string;
  label: string;
  min_age: number;
  max_age: number;
  default_age: number;
  speech_speed: number;
  default_calm_motion: boolean;
  visual_hint: string;
}

export interface CharacterPlugin {
  id: string;
  name: string;
  voice: string;
  personality: string;
  colors: Record<string, string>;
  built_in: boolean;
  preview_url: string;
  poses: Record<string, string>;
}

export interface LanguageOption {
  code: string;
  label: string;
  native_label: string;
  review_label: string | null;
  tts_engines: string[];
}

export interface SentenceTiming {
  index: number;
  text: string;
  tag: string;
  speed: number;
  start: number;
  end: number;
  duration: number;
  pause_after: number;
}

export interface SceneItem {
  scene_number: number;
  title: string;
  scene_type: string;
  visual_motif: string;
  visual_data?: Record<string, unknown>;
  visual_direction?: string;
  purpose: string;
  duration_seconds: number;
  actual_duration_seconds?: number;
  has_audio?: boolean;
  narration: string;
  sentence_timings?: SentenceTiming[];
  on_screen_text: string[];
  visual_description: string;
  main_subject?: string;
  environment?: string;
  camera_angle?: string;
  camera_movement?: string;
  subject_movement?: string;
  lighting?: string;
  transition_to_next: string;
  key_fact?: string;
  formula?: string;
  visual_labels?: string[];
  preview_url?: string | null;
  review_status?: string;
  review_warning?: string;
  regenerated_once?: boolean;
}

export interface QuickCheck {
  question: string;
  options: string[];
  correct_answer: string;
  explanation: string;
}

export interface AccuracyReview {
  checked: boolean;
  status:
    | 'deterministically_verified'
    | 'cross_checked_local'
    | 'needs_manual_verification'
    | 'passed'
    | 'adjusted'
    | 'needs_manual_review';
  quiz_verification_status?: string;
  deterministic_checks?: string[];
  repairs_applied?: string[];
  regenerated_scenes?: number[];
  flagged_scenes?: number[];
  issues_found: string[];
  caveats: string[];
  notes: string;
}

export interface LessonPlan {
  title: string;
  topic: string;
  subject: string;
  target_age: number;
  age_group?: string;
  language?: string;
  language_review_status?: string;
  target_minutes: number;
  estimated_duration_seconds: number;
  prior_knowledge?: string;
  running_example?: string;
  misconception?: string;
  learning_objectives: string[];
  key_concepts: string[];
  story_arc: string;
  facts_stage?: string[];
  generation_mode?: string;
  source_notes_attached?: boolean;
  playback_warning?: string | null;
  reused_approved_library_id?: string;
  reviewed_by?: string;
  scenes: SceneItem[];
  recap: string[];
  quick_check: QuickCheck;
  accuracy_review?: AccuracyReview;
  generated_by: string;
  generated_at: string;
}

export interface LibraryEntry {
  id: string;
  topic: string;
  title: string;
  age_group: string;
  language: string;
  approved: boolean;
  approval_label: string;
  reviewer: string | null;
  approved_at: string | null;
  created_at: string;
  updated_at: string;
  lesson: LessonPlan;
}

export interface ExplainAnotherWayResult {
  analogy_title: string;
  explanation: string;
  visual_motif: string;
  visual_labels: string[];
}

export interface JobLogEntry {
  time: string;
  stage: string;
  message: string;
}

export interface QACheckItem {
  name: string;
  category: 'visual' | 'audio' | 'technical' | 'educational';
  status: 'pass' | 'warn' | 'fail' | 'manual';
  detail: string;
}

export interface QAReport {
  overall_status: 'pass' | 'warn' | 'fail';
  checked_at: string;
  checks: QACheckItem[];
  metrics: {
    width?: number;
    height?: number;
    fps?: number;
    video_codec?: string;
    audio_codec?: string | null;
    duration_seconds?: number;
    file_size_bytes?: number;
    mean_volume_db?: number | null;
    max_volume_db?: number | null;
    black_frames_detected?: number;
  };
  contact_sheet_available?: boolean;
  manual_checks_note: string;
}

export interface VideoJob {
  id: string;
  topic: string;
  title: string;
  subject: string;
  age: number;
  age_group?: string;
  duration_minutes: number;
  enable_tts: boolean;
  voice: string;
  speed?: number;
  model: string;
  character_id?: string;
  calm_motion?: boolean | null;
  color_blind_safe?: boolean;
  language?: string;
  status: JobStatus;
  stage: PipelineStage;
  progress: number;
  message: string;
  elapsed_seconds: number;
  duration_seconds: number | null;
  render_seconds?: number | null;
  fps?: number;
  video_size_bytes: number | null;
  audio_mode: string | null;
  visual_source?: string;
  has_audio: boolean;
  lesson: LessonPlan | null;
  scene_states: Record<string, string>;
  logs: JobLogEntry[];
  error: string | null;
  math_block_reasons?: string[];
  qa_report?: QAReport | null;
  created_at: string;
  updated_at: string;
  completed_at?: string;
  video_url: string | null;
  download_url: string | null;
  thumbnail_url: string | null;
  contact_sheet_url?: string | null;
}

export interface VoiceOption {
  id: string;
  name: string;
  key: string;
  engine: 'kokoro' | 'piper' | 'sapi5';
  quality: string;
  role: string;
  language?: string;
}

export interface HealthResponse {
  status: string;
  app: string;
  offline_ready: boolean;
  ollama: {
    online: boolean;
    url: string;
    models: string[];
    selected_model: string;
    model_available: boolean;
    error: string | null;
  };
  ffmpeg: {
    available: boolean;
    version: string;
  };
  tts: {
    available: boolean;
    engine: string;
    neural_available?: boolean;
    kokoro_available?: boolean;
    voices: VoiceOption[];
  };
  manim_available?: boolean;
  indic_shaping?: {
    font_found: boolean;
    uharfbuzz_installed: boolean;
    pillow_raqm: boolean;
    proper_indic_shaping: boolean;
  };
  queue?: {
    active_job: string | null;
    pending_jobs: string[];
    depth: number;
    workers: number;
  };
  visual_engine?: {
    mode: string;
    label: string;
    diffusion_installed: boolean;
  };
  storage?: {
    output_dir: string;
    disk_free_gb: number;
    total_videos: number;
  };
  output_dir: string;
  total_videos: number;
}

export interface UserPreferences {
  defaultAge: number;
  defaultAgeGroup: string;
  defaultDuration: number;
  enableTts: boolean;
  voice: string;
  speed: number;
  model: string;
  characterId: string;
  calmMotion: boolean;
  colorBlindSafe: boolean;
  language: string;
}
