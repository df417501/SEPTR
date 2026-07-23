export type EnrichmentStatus =
  | "not_started"
  | "in_progress"
  | "verified"
  | "needs_enrichment"
  | "needs_review"
  | "failed";

export type PipelineStage =
  | "not_started"
  | "queued"
  | "sent"
  | "replied"
  | "bounced"
  | "do_not_contact"
  | "researching"
  | "ready"
  | "contacted"
  | "engaged";

export type OutreachChannel = "email" | "linkedin" | "phone" | "other";

export interface CmsAddress {
  street?: string | null;
  city?: string | null;
  state?: string | null;
  zip?: string | null;
}

export interface CmsData {
  facility_id: string;
  name: string;
  address?: CmsAddress | null;
  phone?: string | null;
  ownership_type?: string | null;
  hospital_type?: string | null;
  overall_rating?: number | null;
  source?: string | null;
  ingested_at?: string | null;
  raw?: Record<string, unknown>;
}

export interface EnrichmentBlock<TData = Record<string, unknown>> {
  status: EnrichmentStatus;
  confidence?: number | null;
  reason?: string | null;
  last_checked?: string | null;
  decision_log?: Record<string, unknown> | null;
  data: TData;
  candidates?: unknown[] | null;
  errors?: unknown[] | null;
}

export interface IdentityData {
  official_domain?: string | null;
  homepage_url?: string | null;
  ownership_type?: "independent" | "system" | "unknown" | string | null;
  health_system_name?: string | null;
  health_system_domain?: string | null;
}

export interface SiteSubdomain {
  host: string;
  role?: string | null;
  url?: string | null;
}

export interface SiteData {
  base_domain?: string | null;
  pages?: Record<string, string | null>;
  subdomains?: SiteSubdomain[];
  sitemap_urls?: string[];
}

export interface PersonContact {
  person_id: string;
  full_name?: string | null;
  title?: string | null;
  role_category?: string | null;
  email?: string | null;
  phone?: string | null;
  source_url?: string | null;
  confidence?: number | null;
  status?: "verified" | "needs_review" | "inferred" | string;
}

export interface ContactsData {
  people?: PersonContact[];
}

export interface OutreachSequence {
  sequence_id: string;
  person_id: string;
  channel: OutreachChannel | string;
  status: PipelineStage | string;
  template_id?: string | null;
  last_event_at?: string | null;
  events?: Array<Record<string, unknown>>;
}

export interface OutreachData {
  sequences?: OutreachSequence[];
  suppressions?: Array<Record<string, unknown>>;
}

export interface HospitalProfile {
  profile_id: string;
  created_at?: string | null;
  updated_at?: string | null;
  schema_version?: string | null;
  cms: CmsData;
  identity?: EnrichmentBlock<IdentityData>;
  site?: EnrichmentBlock<SiteData>;
  contacts?: EnrichmentBlock<ContactsData>;
  outreach?: EnrichmentBlock<OutreachData>;
  signals?: Array<Record<string, unknown>>;
}

export interface HospitalListResponse {
  items: HospitalProfile[];
  total: number;
  page: number;
  page_size: number;
}

export interface HealthResponse {
  status?: string;
  ok?: boolean;
  version?: string;
  service?: string;
  [key: string]: unknown;
}

export interface AnalyticsSummary {
  total_hospitals?: number;
  verified_identity?: number;
  needs_review?: number;
  contacts_found?: number;
  active_pipeline?: number;
  reply_rate?: number;
  [key: string]: unknown;
}

export interface FunnelStep {
  stage: string;
  count: number;
  rate?: number | null;
}

export interface DashboardStats {
  total_hospitals?: number;
  identity_verified?: number;
  needs_review?: number;
  needs_enrichment?: number;
  contacts_ready?: number;
  outreach_active?: number;
  jobs_running?: number;
  [key: string]: unknown;
}

export interface PipelineRecord {
  profile_id: string;
  hospital_name: string;
  stage: string;
  owner?: string | null;
  next_step?: string | null;
  updated_at?: string | null;
  contact_count?: number | null;
}

export interface NotePayload {
  body: string;
  category?: string;
}

export interface JobPayload {
  job_type: string;
  profile_id?: string;
  parameters?: Record<string, unknown>;
}
