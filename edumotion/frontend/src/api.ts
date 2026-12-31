import type {
  AgeProfile,
  CharacterPlugin,
  ExplainAnotherWayResult,
  HealthResponse,
  LanguageOption,
  LessonPlan,
  LibraryEntry,
  VideoJob,
} from './types';

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
  });
  let data: unknown = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }
  if (!res.ok) {
    const errMsg =
      data && typeof data === 'object' && 'error' in data && typeof (data as { error: unknown }).error === 'string'
        ? (data as { error: string }).error
        : `Request failed (${res.status})`;
    throw new Error(errMsg);
  }
  return data as T;
}

export interface CreateJobPayload {
  topic: string;
  age: number;
  age_group?: string;
  duration_minutes: number;
  enable_tts: boolean;
  voice: string;
  speed?: number;
  model?: string;
  character_id?: string;
  calm_motion?: boolean;
  color_blind_safe?: boolean;
  source_notes?: string;
  language?: string;
  lesson?: LessonPlan;
  bypass_library?: boolean;
}

export const api = {
  health: (model?: string) =>
    request<HealthResponse>(model ? `/api/health?model=${encodeURIComponent(model)}` : '/api/health'),
  refreshHealth: (model?: string) =>
    request<HealthResponse>(
      `/api/health?refresh=1${model ? `&model=${encodeURIComponent(model)}` : ''}`,
    ),
  listVideos: () => request<{ videos: VideoJob[] }>('/api/videos'),
  getJob: (jobId: string) => request<VideoJob>(`/api/jobs/${encodeURIComponent(jobId)}`),
  planStoryboard: (payload: {
    topic: string;
    age: number;
    age_group?: string;
    duration_minutes: number;
    model?: string;
    source_notes?: string;
    language?: string;
  }) =>
    request<{ lesson: LessonPlan }>('/api/plan', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  createJob: (payload: CreateJobPayload) =>
    request<VideoJob>('/api/jobs', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  regenerateJob: (jobId: string, overrides?: Partial<CreateJobPayload>) =>
    request<VideoJob>(`/api/jobs/${encodeURIComponent(jobId)}/regenerate`, {
      method: 'POST',
      body: JSON.stringify(overrides ?? {}),
    }),
  deleteJob: (jobId: string) =>
    request<{ deleted: string }>(`/api/jobs/${encodeURIComponent(jobId)}`, {
      method: 'DELETE',
    }),
  listAgeProfiles: () => request<{ profiles: AgeProfile[] }>('/api/age-profiles'),
  listCharacters: () => request<{ characters: CharacterPlugin[] }>('/api/characters'),
  createCharacter: (payload: {
    name: string;
    body_style: string;
    accessory: string;
    voice: string;
    personality?: string;
    colors: { skin: string; primary: string; accent: string; hair: string };
  }) =>
    request<CharacterPlugin>('/api/characters', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  listLanguages: () =>
    request<{ languages: LanguageOption[]; shaping: { proper_indic_shaping: boolean; font_found: boolean; uharfbuzz_installed: boolean } }>('/api/languages'),
  getPronunciation: () => request<{ entries: Record<string, string> }>('/api/pronunciation'),
  savePronunciation: (entries: Record<string, string>) =>
    request<{ entries: Record<string, string> }>('/api/pronunciation', {
      method: 'POST',
      body: JSON.stringify({ entries }),
    }),
  previewVoice: (payload: { voice: string; speed?: number; text?: string }) =>
    request<{ audio_url: string; engine: string; duration: number }>('/api/voice-preview', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  explainAnotherWay: (payload: { topic: string; previous_motif?: string; age?: number; model?: string }) =>
    request<ExplainAnotherWayResult>('/api/explain-another-way', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getPinStatus: () =>
    request<{ pin_configured: boolean; locked: boolean; retry_after_seconds: number; attempts_remaining: number }>('/api/library/pin/status'),
  setupTeacherPin: (pin: string, current_pin?: string) =>
    request<{ pin_configured: boolean; locked: boolean; retry_after_seconds: number; attempts_remaining: number }>('/api/library/pin/setup', {
      method: 'POST',
      body: JSON.stringify(current_pin ? { pin, current_pin } : { pin }),
    }),
  listLibrary: () => request<{ items: LibraryEntry[] }>('/api/library'),
  saveLibrary: (payload: { lesson: LessonPlan; age_group: string; language: string }) =>
    request<LibraryEntry>('/api/library', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  editLibrary: (id: string, lesson: LessonPlan, pin: string) =>
    request<LibraryEntry>(`/api/library/${encodeURIComponent(id)}`, {
      method: 'PUT',
      body: JSON.stringify({ lesson, pin }),
    }),
  approveLibrary: (id: string, reviewer: string, pin: string) =>
    request<LibraryEntry>(`/api/library/${encodeURIComponent(id)}/approve`, {
      method: 'POST',
      body: JSON.stringify({ reviewer, pin }),
    }),
  revokeLibrary: (id: string) =>
    request<LibraryEntry>(`/api/library/${encodeURIComponent(id)}/revoke`, {
      method: 'POST',
      body: JSON.stringify({}),
    }),
};

export function formatDuration(seconds: number | null | undefined): string {
  if (!seconds || !Number.isFinite(seconds)) return '0:00';
  const total = Math.max(0, Math.round(seconds));
  const m = Math.floor(total / 60);
  const s = total % 60;
  return `${m}:${s.toString().padStart(2, '0')}`;
}

export function formatBytes(bytes: number | null | undefined): string {
  if (!bytes || bytes <= 0) return 'n/a';
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function formatDate(iso: string | undefined): string {
  if (!iso) return '';
  try {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso.slice(0, 10);
    return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
  } catch {
    return iso.slice(0, 10);
  }
}

export function formatSubject(subject: string | undefined): string {
  if (!subject) return 'General';
  return subject
    .split('_')
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ');
}
