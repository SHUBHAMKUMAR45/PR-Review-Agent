import Link from "next/link";
import { api } from "./lib/api";
import { SeverityBadge } from "./components/SeverityBadge";

function worstSeverity(findings: { severity: string }[]): string {
  const order = ["critical", "high", "medium", "low", "info"];
  for (const s of order) {
    if (findings.some((f) => f.severity === s)) return s;
  }
  return "info";
}

export default async function DashboardPage() {
  const [reviews, cost] = await Promise.all([
    api.listReviews(20).catch(() => []),
    api.costToday().catch(() => ({ total_cost_usd: 0, by_agent: {} })),
  ]);

  return (
    <div className="space-y-10">
      <section>
        <div className="mb-3 text-xs uppercase tracking-widest" style={{ color: "var(--text-faint)" }}>
          Spend — today
        </div>
        <div className="grid grid-cols-2 gap-px sm:grid-cols-4" style={{ background: "var(--border)" }}>
          <div className="p-4" style={{ background: "var(--bg-raised)" }}>
            <div className="text-2xl font-bold" style={{ color: "var(--accent)" }}>
              ${cost.total_cost_usd.toFixed(4)}
            </div>
            <div className="mt-1 text-[10px] uppercase tracking-wider" style={{ color: "var(--text-faint)" }}>
              total
            </div>
          </div>
          {Object.entries(cost.by_agent).map(([agent, amount]) => (
            <div key={agent} className="p-4" style={{ background: "var(--bg-raised)" }}>
              <div className="text-2xl font-bold" style={{ color: "var(--text)" }}>
                ${amount.toFixed(4)}
              </div>
              <div className="mt-1 text-[10px] uppercase tracking-wider" style={{ color: "var(--text-faint)" }}>
                {agent}
              </div>
            </div>
          ))}
        </div>
      </section>

      <section>
        <div className="mb-3 text-xs uppercase tracking-widest" style={{ color: "var(--text-faint)" }}>
          Recent reviews
        </div>
        {reviews.length === 0 ? (
          <div
            className="border border-dashed p-8 text-center text-sm"
            style={{ borderColor: "var(--border)", color: "var(--text-faint)" }}
          >
            No reviews yet — nothing has posted through the backend at{" "}
            <code>{process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"}</code> in this environment.
          </div>
        ) : (
          <div className="border" style={{ borderColor: "var(--border)" }}>
            {reviews.map((r, i) => (
              <Link
                key={r.id}
                href={`/reviews/${r.id}`}
                className="flex items-center justify-between gap-4 px-4 py-3 text-sm transition-colors hover:bg-[var(--bg-raised)]"
                style={{
                  borderTop: i === 0 ? "none" : "1px solid var(--border)",
                }}
              >
                <div className="flex min-w-0 items-center gap-3">
                  <SeverityBadge severity={worstSeverity(r.findings)} />
                  <span className="truncate" style={{ color: "var(--text)" }}>
                    {r.repo} <span style={{ color: "var(--text-faint)" }}>#{r.pr_number}</span>
                  </span>
                </div>
                <div className="flex shrink-0 items-center gap-4 text-xs" style={{ color: "var(--text-dim)" }}>
                  <span>{r.findings.length} finding{r.findings.length === 1 ? "" : "s"}</span>
                  <span
                    className="rounded-sm px-2 py-0.5 uppercase tracking-wider"
                    style={{
                      color: r.action === "request_changes" ? "var(--sev-critical)" : "var(--text-dim)",
                      background: r.action === "request_changes" ? "var(--sev-critical-bg)" : "var(--bg-inset)",
                    }}
                  >
                    {r.action.replace("_", " ")}
                  </span>
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
