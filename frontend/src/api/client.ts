import type {
  AnalyticsSummary,
  DashboardStats,
  EnrichmentStatus,
  FunnelStep,
  HealthResponse,
  HospitalListResponse,
  HospitalProfile,
  JobPayload,
  NotePayload,
  PipelineRecord,
} from "../types";

export const API_BASE_URL =
  import.meta.env.VITE_API_URL?.replace(/\/$/, "") ?? "http://127.0.0.1:8000";

type QueryValue = string | number | boolean | null | undefined;

function buildUrl(path: string, query?: Record<string, QueryValue>) {
  const url = new URL(path, API_BASE_URL);
  Object.entries(query ?? {}).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      url.searchParams.set(key, String(value));
    }
  });
  return url.toString();
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  query?: Record<string, QueryValue>,
): Promise<T> {
  const response = await fetch(buildUrl(path, query), {
    ...options,
    headers: {
      Accept: "application/json",
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...options.headers,
    },
  });

  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || `Request failed with status ${response.status}`);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function normalizeHospitalList(data: unknown, page: number, pageSize: number): HospitalListResponse {
  if (Array.isArray(data)) {
    return {
      items: data as HospitalProfile[],
      total: data.length,
      page,
      page_size: pageSize,
    };
  }

  if (!isRecord(data)) {
    return { items: [], total: 0, page, page_size: pageSize };
  }

  const items =
    data.items ?? data.hospitals ?? data.results ?? data.profiles ?? data.data ?? [];
  const total =
    data.total ?? data.total_count ?? data.count ?? (Array.isArray(items) ? items.length : 0);

  return {
    items: Array.isArray(items) ? (items as HospitalProfile[]) : [],
    total: Number(total) || 0,
    page: Number(data.page ?? page) || page,
    page_size: Number(data.page_size ?? data.pageSize ?? pageSize) || pageSize,
  };
}

function normalizeFunnel(data: unknown): FunnelStep[] {
  if (Array.isArray(data)) {
    return data.map((item) => {
      if (isRecord(item)) {
        return {
          stage: String(item.stage ?? item.name ?? item.label ?? "Unknown"),
          count: Number(item.count ?? item.value ?? 0),
          rate: item.rate === undefined || item.rate === null ? null : Number(item.rate),
        };
      }
      return { stage: String(item), count: 0, rate: null };
    });
  }

  if (isRecord(data)) {
    const nested = data.steps ?? data.funnel ?? data.items;
    if (Array.isArray(nested)) {
      return normalizeFunnel(nested);
    }

    return Object.entries(data)
      .filter(([, value]) => typeof value === "number")
      .map(([stage, count]) => ({ stage, count: Number(count), rate: null }));
  }

  return [];
}

function normalizePipelineRecords(data: unknown): PipelineRecord[] {
  if (Array.isArray(data)) {
    return data as PipelineRecord[];
  }

  if (isRecord(data)) {
    const nested = data.items ?? data.records ?? data.pipeline ?? data.results ?? data.data;
    if (Array.isArray(nested)) {
      return nested as PipelineRecord[];
    }
  }

  return [];
}

export interface HospitalListParams {
  q?: string;
  page?: number;
  page_size?: number;
  identity_status?: EnrichmentStatus | "";
  pipeline_stage?: string;
}

export const api = {
  async health() {
    return request<HealthResponse>("/api/health");
  },

  async listHospitals(params: HospitalListParams = {}) {
    const page = params.page ?? 1;
    const pageSize = params.page_size ?? 20;
    const data = await request<unknown>("/api/hospitals", {}, { ...params, page, page_size: pageSize });
    return normalizeHospitalList(data, page, pageSize);
  },

  async getHospital(profileId: string) {
    return request<HospitalProfile>(`/api/hospitals/${encodeURIComponent(profileId)}`);
  },

  async getHospitalIdentity(profileId: string) {
    return request<HospitalProfile["identity"]>(
      `/api/hospitals/${encodeURIComponent(profileId)}/identity`,
    );
  },

  async getHospitalContacts(profileId: string) {
    return request<Record<string, unknown>>(
      `/api/hospitals/${encodeURIComponent(profileId)}/contacts`,
    );
  },

  async listContactDirectory(q?: string) {
    return request<{ items: any[]; total: number }>("/api/contacts", {}, { q });
  },

  async runWorkflow(payload: { profile_id?: string; limit?: number; force?: boolean }) {
    return request<unknown>("/api/workflow/run", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async identityReview() {
    const data = await request<{ needs_review?: unknown[]; needs_enrichment?: unknown[] }>(
      "/api/identity/review",
    );
    const review = [...(data.needs_review ?? []), ...(data.needs_enrichment ?? [])];
    return review as any[];
  },

  async getHospitalPipeline(profileId: string) {
    return request<unknown>(`/api/hospitals/${encodeURIComponent(profileId)}/pipeline`);
  },

  async updateHospitalPipeline(profileId: string, payload: Record<string, unknown>) {
    return request<unknown>(`/api/hospitals/${encodeURIComponent(profileId)}/pipeline`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },

  async addHospitalNote(profileId: string, payload: NotePayload) {
    return request<unknown>(`/api/hospitals/${encodeURIComponent(profileId)}/notes`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async analyticsSummary() {
    return request<AnalyticsSummary>("/api/analytics/summary");
  },

  async analyticsFunnel() {
    const data = await request<unknown>("/api/analytics/funnel");
    return normalizeFunnel(data);
  },

  async dashboardStats() {
    return request<DashboardStats>("/api/stats/dashboard");
  },

  async enqueueJob(payload: JobPayload) {
    return request<unknown>("/api/jobs/enqueue", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  normalizePipelineRecords,
};
