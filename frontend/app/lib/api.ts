// Talks to the FastAPI backend (src/api/app.py). No real auth exists
// yet (security/rbac.py's own docstring says so plainly) -- X-Role is
// sent as a static header rather than derived from a real session,
// which is a stand-in, not a security boundary. Swap this for a real
// identity source before this touches anything that isn't localhost.
const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
const DEMO_ROLE = "admin";

export type Finding = {
  id: string;
  agent_type: string;
  severity: "critical" | "high" | "medium" | "low" | "info";
  category: string;
  summary: string;
  file_path: string;
  line_start: number;
  line_end: number;
  rationale: string;
  suggestion: string | null;
  confidence: number;
};

export type Review = {
  id: string;
  repo: string;
  pr_number: number;
  base_sha: string;
  head_sha: string;
  overall_confidence: number;
  has_critical: boolean;
  action: "comment" | "request_changes";
  created_at: string;
  findings: Finding[];
};

export type CostSummary = {
  total_cost_usd: number;
  by_agent: Record<string, number>;
};

export type HitlEntry = {
  id: string;
  review_id: string;
  status: string;
  assigned_to: string | null;
  created_at: string;
};

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { "X-Role": DEMO_ROLE, ...(init?.headers ?? {}) },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`${path} -> ${res.status}`);
  }
  return res.json();
}

export const api = {
  listReviews: (limit = 20) => apiFetch<Review[]>(`/reviews?limit=${limit}`),
  getReview: (id: string) => apiFetch<Review>(`/reviews/${id}`),
  costToday: () => apiFetch<CostSummary>("/economics/today"),
  pendingHitl: () => apiFetch<HitlEntry[]>("/hitl/pending"),
  resolveHitl: (id: string, status: "approved" | "rejected") =>
    apiFetch<{ status: string }>(`/hitl/${id}/resolve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    }),
};
