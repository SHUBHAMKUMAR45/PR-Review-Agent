"""
Threshold-based alerts over event data -- deliberately simple (compare a
number to a threshold), not a rules engine. The L8 catalog's defenses
this maps to: human-bottleneck (escalation-rate monitoring) and the
almost-right problem (a rising rejection_rate signals drift worth a
human look, even before it's provably wrong).
"""
from dataclasses import dataclass


@dataclass
class Alert:
    severity: str  # "warning" | "critical"
    message: str


def check_cost_threshold(total_cost_usd: float, threshold_usd: float) -> Alert | None:
    if total_cost_usd > threshold_usd:
        return Alert(severity="critical", message=f"cost ${total_cost_usd:.4f} exceeded threshold ${threshold_usd:.4f}")
    return None


def check_rejection_rate(rejection_rate: float, warning_at: float = 0.3, critical_at: float = 0.5) -> Alert | None:
    if rejection_rate >= critical_at:
        return Alert(severity="critical", message=f"rejection rate {rejection_rate:.0%} at or above {critical_at:.0%}")
    if rejection_rate >= warning_at:
        return Alert(severity="warning", message=f"rejection rate {rejection_rate:.0%} at or above {warning_at:.0%}")
    return None
