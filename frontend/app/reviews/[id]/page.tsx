import Link from "next/link";
import { notFound } from "next/navigation";
import { api } from "../../lib/api";
import { SeverityBadge } from "../../components/SeverityBadge";

export default async function ReviewDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;

  let review;
  try {
    review = await api.getReview(id);
  } catch {
    notFound();
  }
  if (!review) notFound();

  const sorted = [...review.findings].sort((a, b) => {
    const order = { critical: 0, high: 1, medium: 2, low: 3, info: 4 };
    return (order[a.severity] ?? 5) - (order[b.severity] ?? 5);
  });

  return (
    <div className="space-y-8">
      <Link href="/" className="text-xs uppercase tracking-widest" style={{ color: "var(--text-faint)" }}>
        ← back to reviews
      </Link>

      <div>
        <h1 className="text-xl font-bold" style={{ color: "var(--text)" }}>
          {review.repo} <span style={{ color: "var(--text-faint)" }}>#{review.pr_number}</span>
        </h1>
        <div className="mt-2 flex flex-wrap items-center gap-4 text-xs" style={{ color: "var(--text-dim)" }}>
          <span>confidence {(review.overall_confidence * 100).toFixed(0)}%</span>
          <span>·</span>
          <span className="truncate">{review.head_sha.slice(0, 12)}</span>
          <span>·</span>
          <span
            className="rounded-sm px-2 py-0.5 uppercase tracking-wider"
            style={{
              color: review.action === "request_changes" ? "var(--sev-critical)" : "var(--accent)",
              background: review.action === "request_changes" ? "var(--sev-critical-bg)" : "var(--accent-dim)",
            }}
          >
            {review.action.replace("_", " ")}
          </span>
        </div>
      </div>

      <div className="space-y-3">
        {sorted.length === 0 ? (
          <div className="border border-dashed p-8 text-center text-sm" style={{ borderColor: "var(--border)", color: "var(--text-faint)" }}>
            No findings on this review.
          </div>
        ) : (
          sorted.map((f) => (
            <div key={f.id} className="border p-4" style={{ borderColor: "var(--border)", background: "var(--bg-raised)" }}>
              <div className="flex items-start justify-between gap-4">
                <div className="flex items-center gap-2">
                  <SeverityBadge severity={f.severity} />
                  <span className="text-[10px] uppercase tracking-wider" style={{ color: "var(--text-faint)" }}>
                    {f.agent_type}
                  </span>
                  <span className="text-[10px]" style={{ color: "var(--text-faint)" }}>
                    {f.category}
                  </span>
                </div>
                <span className="shrink-0 text-[10px]" style={{ color: "var(--text-faint)" }}>
                  confidence {(f.confidence * 100).toFixed(0)}%
                </span>
              </div>
              <div className="mt-3 text-sm font-bold" style={{ color: "var(--text)" }}>
                {f.summary}
              </div>
              <div className="mt-1 text-xs" style={{ color: "var(--accent)" }}>
                {f.file_path}:{f.line_start}
              </div>
              <p className="mt-2 text-sm leading-relaxed" style={{ color: "var(--text-dim)" }}>
                {f.rationale}
              </p>
              {f.suggestion && (
                <div className="mt-3 border-l-2 pl-3 text-sm" style={{ borderColor: "var(--accent)", color: "var(--text)" }}>
                  {f.suggestion}
                </div>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
