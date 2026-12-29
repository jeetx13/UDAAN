export type NavTab = 'create' | 'videos' | 'how-it-works' | 'settings';

export type JobStatus = 'running' | 'completed' | 'failed';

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
  | 'error';

export type VoiceProfile = 'lessac' | 'ryan' | 'zira' | 'david';

export interface SceneItem {
  scene_number: number;
  title: string;
  scene_type: string;
  visual_motif: string;
  visual_direction?: string;
  purpose: string;
  duration_seconds: number;
  actual_duration_seconds?: number;
  has_audio?: boolean;
  narration: string;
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
}

export interface QuickCheck {
  question: string;
  options: string[];
  correct_answer: string;
  explanation: string;
}

export interface AccuracyReview {
  checked: boolean;
  status: 'deterministically_verified' | 'cross_checked_local' | 'needs_manual_verification' | 'passed' | 'adjusted' | 'needs_manual_review';
  deterministic_checks?: string[];
  repairs_applied?: string[];
  issues_found: string[];
  caveats: string[];
  notes: string;
}

export interface LessonPlan {
  title: string;
  topic: string;
  subject: string;
  target_age: number;
  target_minutes: number;
  estimated_duration_seconds: number;
  prior_knowledge?: string;
  running_example?: string;
  misconception?: string;
  learning_objectives: string[];
  key_concepts: string[];
  story_arc: string;
  scenes: SceneItem[];
  recap: string[];
  quick_check: QuickCheck;
  accuracy_review?: AccuracyReview;
  generated_by: string;
  generated_at: string;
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
  duration_minutes: number;
  enable_tts: boolean;
  voice: string;
  model: string;
  status: JobStatus;
  stage: PipelineStage;
  progress: number;
  message: string;
  elapsed_seconds: number;
  duration_seconds: number | null;
  video_size_bytes: number | null;
  audio_mode: string | null;
  visual_source?: string;
  has_audio: boolean;
  lesson: LessonPlan | null;
  scene_states: Record<string, string>;
  logs: JobLogEntry[];
  error: string | null;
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
  engine: 'piper' | 'sapi5';
  quality: string;
  role: string;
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
    voices: VoiceOption[];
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
  defaultDuration: number;
  enableTts: boolean;
  voice: string;
}

export interface ExampleTopic {
  subject: string;
  topic: string;
  dotColor: string;
}
