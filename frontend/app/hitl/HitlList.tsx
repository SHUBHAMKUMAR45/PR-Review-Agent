"use client";

import { useState, useTransition } from "react";
import type { HitlEntry } from "../lib/api";

export function HitlList({ initialEntries, apiBase }: { initialEntries: HitlEntry[]; apiBase: string }) {
  const [entries, setEntries] = useState(initialEntries);
  const [isPending, startTransition] = useTransition();

  async function resolve(id: string, status: "approved" | "rejected") {
    startTransition(async () => {
      const res = await fetch(`${apiBase}/hitl/${id}/resolve`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Role": "admin" },
        body: JSON.stringify({ status }),
      });
      if (res.ok) {
        setEntries((prev) => prev.filter((e) => e.id !== id));
      }
    });
  }

  if (entries.length === 0) {
    return (
      <div
        className="border border-dashed p-8 text-center text-sm"
        style={{ borderColor: "var(--border)", color: "var(--text-faint)" }}
      >
        Queue is empty.
      </div>
    );
  }

  return (
    <div className="border" style={{ borderColor: "var(--border)" }}>
      {entries.map((entry, i) => (
        <div
          key={entry.id}
          className="flex items-center justify-between gap-4 px-4 py-3 text-sm"
          style={{ borderTop: i === 0 ? "none" : "1px solid var(--border)" }}
        >
          <div className="min-w-0">
            <a href={`/reviews/${entry.review_id}`} className="truncate hover:text-[var(--accent)]" style={{ color: "var(--text)" }}>
              review {entry.review_id.slice(0, 8)}
            </a>
            <div className="mt-0.5 text-[10px] uppercase tracking-wider" style={{ color: "var(--text-faint)" }}>
              {entry.assigned_to ? `assigned: ${entry.assigned_to}` : "unassigned"} · {new Date(entry.created_at).toLocaleString()}
            </div>
          </div>
          <div className="flex shrink-0 gap-2">
            <button
              disabled={isPending}
              onClick={() => resolve(entry.id, "approved")}
              className="rounded-sm border px-3 py-1 text-[10px] font-bold uppercase tracking-wider transition-colors disabled:opacity-40"
              style={{ borderColor: "var(--accent)", color: "var(--accent)" }}
            >
              Approve
            </button>
            <button
              disabled={isPending}
              onClick={() => resolve(entry.id, "rejected")}
              className="rounded-sm border px-3 py-1 text-[10px] font-bold uppercase tracking-wider transition-colors disabled:opacity-40"
              style={{ borderColor: "var(--sev-critical)", color: "var(--sev-critical)" }}
            >
              Reject
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}
