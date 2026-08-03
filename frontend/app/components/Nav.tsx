import Link from "next/link";

export function Nav() {
  return (
    <header className="flex items-center justify-between border-b pb-4" style={{ borderColor: "var(--border-bright)" }}>
      <Link href="/" className="flex items-center gap-3">
        <span
          className="pulse-dot inline-block h-2.5 w-2.5 rounded-full"
          style={{ background: "var(--accent)", boxShadow: "0 0 12px var(--accent)" }}
        />
        <span className="text-sm font-bold tracking-[0.2em] uppercase" style={{ color: "var(--text)" }}>
          PR Review Agent
        </span>
        <span className="text-xs" style={{ color: "var(--text-faint)" }}>/ console</span>
      </Link>
      <nav className="flex gap-6 text-xs uppercase tracking-widest">
        <Link href="/" className="transition-colors hover:text-[var(--accent)]" style={{ color: "var(--text-dim)" }}>
          Reviews
        </Link>
        <Link href="/hitl" className="transition-colors hover:text-[var(--accent)]" style={{ color: "var(--text-dim)" }}>
          HITL Queue
        </Link>
      </nav>
    </header>
  );
}
