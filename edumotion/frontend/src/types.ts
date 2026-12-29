export type NavTab = 'create' | 'videos' | 'how-it-works' | 'settings';

export type JobStatus = 'running' | 'completed' | 'failed';

export type PipelineStage =
  | 'queued'
  | 'connecting_ai'
  | 'planning'
  | 'narration'
  | 'rendering'
  | 'assembling'
  | 'completed'
  | 'error';

export interface SceneItem {
  scene_number: number;
  title: string;
  scene_type: string;
  visual_motif: string;
  purpose: string;
  duration_seconds: number;
  actual_duration_seconds?: number;
  has_audio?: boolean;
  narration: string;
  on_screen_text: string[];
  visual_description: string;
  motion_direction: string;
  transition_to_next: string;
  key_fact?: string;
  preview_url?: string | null;
}

export interface QuickCheck {
  question: string;
  options: string[];
  correct_answer: string;
  explanation: string;
}

export interface LessonPlan {
  title: string;
  topic: string;
  subject: string;
  target_age: number;
  target_minutes: number;
  estimated_duration_seconds: number;
  learning_objectives: string[];
  key_concepts: string[];
  story_arc: string;
  scenes: SceneItem[];
  recap: string[];
  quick_check: QuickCheck;
  generated_by: string;
  generated_at: string;
}

export interface JobLogEntry {
  time: string;
  stage: string;
  message: string;
}

export interface VideoJob {
  id: string;
  topic: string;
  title: string;
  subject: string;
  age: number;
  duration_minutes: number;
  enable_tts: boolean;
  voice: 'zira' | 'david';
  model: string;
  status: JobStatus;
  stage: PipelineStage;
  progress: number;
  message: string;
  elapsed_seconds: number;
  duration_seconds: number | null;
  video_size_bytes: number | null;
  audio_mode: string | null;
  has_audio: boolean;
  lesson: LessonPlan | null;
  scene_states: Record<string, string>;
  logs: JobLogEntry[];
  error: string | null;
  created_at: string;
  updated_at: string;
  completed_at?: string;
  video_url: string | null;
  download_url: string | null;
  thumbnail_url: string | null;
}

export interface HealthResponse {
  status: string;
  app: string;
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
    voices: Array<{ id: string; name: string; key: string }>;
  };
  output_dir: string;
  total_videos: number;
}

export interface UserPreferences {
  defaultAge: number;
  defaultDuration: number;
  enableTts: boolean;
  voice: 'zira' | 'david';
}

export interface ExampleTopic {
  subject: string;
  label: string;
  topic: string;
  accent: string;
}
