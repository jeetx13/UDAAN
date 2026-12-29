import type { HealthResponse, VideoJob } from './types';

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

export const api = {
  health: () => request<HealthResponse>('/api/health'),
  listVideos: () => request<{ videos: VideoJob[] }>('/api/videos'),
  getJob: (jobId: string) => request<VideoJob>(`/api/jobs/${encodeURIComponent(jobId)}`),
  createJob: (payload: {
    topic: string;
    age: number;
    duration_minutes: number;
    enable_tts: boolean;
    voice: string;
  }) =>
    request<VideoJob>('/api/jobs', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  regenerateJob: (
    jobId: string,
    overrides?: Partial<{
      topic: string;
      age: number;
      duration_minutes: number;
      enable_tts: boolean;
      voice: string;
    }>,
  ) =>
    request<VideoJob>(`/api/jobs/${encodeURIComponent(jobId)}/regenerate`, {
      method: 'POST',
      body: JSON.stringify(overrides ?? {}),
    }),
  deleteJob: (jobId: string) =>
    request<{ deleted: string }>(`/api/jobs/${encodeURIComponent(jobId)}`, {
      method: 'DELETE',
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
