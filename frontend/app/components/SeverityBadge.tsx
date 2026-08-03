const SEVERITY_STYLES: Record<string, { fg: string; bg: string; border: string }> = {
  critical: { fg: "var(--sev-critical)", bg: "var(--sev-critical-bg)", border: "var(--sev-critical)" },
  high: { fg: "var(--sev-high)", bg: "var(--sev-high-bg)", border: "var(--sev-high)" },
  medium: { fg: "var(--sev-medium)", bg: "var(--sev-medium-bg)", border: "var(--sev-medium)" },
  low: { fg: "var(--sev-low)", bg: "var(--sev-low-bg)", border: "var(--sev-low)" },
  info: { fg: "var(--sev-info)", bg: "var(--sev-info-bg)", border: "var(--sev-info)" },
};

export function SeverityBadge({ severity }: { severity: string }) {
  const style = SEVERITY_STYLES[severity] ?? SEVERITY_STYLES.info;
  return (
    <span
      className="inline-flex items-center rounded-sm border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider"
      style={{ color: style.fg, background: style.bg, borderColor: style.border }}
    >
      {severity}
    </span>
  );
}
