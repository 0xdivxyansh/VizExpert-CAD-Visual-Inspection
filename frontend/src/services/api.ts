import type {
  AppSettings,
  DatasetDetail,
  DatasetSummary,
  HealthStatus,
  InspectionDetailResponse,
  InspectionStatusResponse,
  InspectionSummaryItem,
  OverviewMetrics,
} from '../types/inspection';

const API_ORIGIN = ((import.meta.env.VITE_API_BASE_URL as string | undefined) || '').trim().replace(/\/+$/, '');
const SESSION_KEY = 'vizexpert_session_id';

export function getSessionId(): string {
  try {
    const existing = window.localStorage.getItem(SESSION_KEY);
    if (existing && /^[A-Za-z0-9_-]{8,64}$/.test(existing)) {
      return existing;
    }
    const generated =
      typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
        ? crypto.randomUUID().replace(/-/g, '')
        : `sess_${Math.random().toString(36).slice(2, 14)}${Date.now().toString(36)}`;
    window.localStorage.setItem(SESSION_KEY, generated);
    return generated;
  } catch {
    return 'browser_session_default';
  }
}

export function resolveApiUrl(path: string): string {
  if (!path) return '';
  if (/^https?:\/\//i.test(path)) return path;
  const normalized = path.startsWith('/') ? path : `/${path}`;
  return API_ORIGIN ? `${API_ORIGIN}${normalized}` : normalized;
}

export function resolveSessionUrl(path: string): string {
  const base = resolveApiUrl(path);
  if (!base) return '';
  const sep = base.includes('?') ? '&' : '?';
  return `${base}${sep}sid=${encodeURIComponent(getSessionId())}`;
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers || {});
  headers.set('X-VizExpert-Session', getSessionId());

  const res = await fetch(resolveApiUrl(`/api${path}`), {
    ...init,
    headers,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errBody = await res.json();
      detail = errBody.detail || detail;
    } catch {
      // ignore non-json error bodies
    }
    throw new Error(detail);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => requestJson<HealthStatus>('/health'),
  overview: () => requestJson<OverviewMetrics>('/overview'),
  listDatasets: () => requestJson<DatasetSummary[]>('/datasets'),
  getDataset: (id: string) => requestJson<DatasetDetail>(`/datasets/${encodeURIComponent(id)}`),
  listInspections: (params?: { search?: string; decision?: string; dataset_id?: string }) => {
    const qs = new URLSearchParams();
    if (params?.search) qs.set('search', params.search);
    if (params?.decision && params.decision !== 'ALL') qs.set('decision', params.decision);
    if (params?.dataset_id && params.dataset_id !== 'ALL') qs.set('dataset_id', params.dataset_id);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return requestJson<InspectionSummaryItem[]>(`/inspections${suffix}`);
  },
  getInspection: (id: string) => requestJson<InspectionDetailResponse>(`/inspections/${encodeURIComponent(id)}`),
  getInspectionStatus: (id: string) =>
    requestJson<InspectionStatusResponse>(`/inspections/${encodeURIComponent(id)}/status`),
  createInspection: (formData: FormData) =>
    requestJson<InspectionSummaryItem>('/inspections', { method: 'POST', body: formData }),
  deleteInspection: (id: string) =>
    requestJson<void>(`/inspections/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  getSettings: () => requestJson<AppSettings>('/settings'),
  updateSettings: (payload: AppSettings) =>
    requestJson<AppSettings>('/settings', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  resetSettings: () => requestJson<AppSettings>('/settings/reset', { method: 'POST' }),
};
