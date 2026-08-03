import { api } from "../lib/api";
import { HitlList } from "./HitlList";

export default async function HitlPage() {
  const entries = await api.pendingHitl().catch(() => []);
  const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold" style={{ color: "var(--text)" }}>
          Human-in-the-loop queue
        </h1>
        <p className="mt-1 text-xs" style={{ color: "var(--text-faint)" }}>
          Reviews the agent flagged as low-confidence or held for a human call. Resolving here
          does not touch GitHub — the agent&apos;s own posted comment/review is separate
          (ADR-004). This queue exists per the original design&apos;s module map; whether it or
          GitHub&apos;s native review state is authoritative is still open, see docs/hitl/queue.py.
        </p>
      </div>
      <HitlList initialEntries={entries} apiBase={apiBase} />
    </div>
  );
}
