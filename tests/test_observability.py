from src.observability import RunLog, estimate_cost


def test_estimate_cost_scales_with_tokens():
    cheap = estimate_cost("claude-haiku-4-5-20251001", 1000, 500)
    expensive = estimate_cost("claude-sonnet-4-6", 1000, 500)
    assert expensive > cheap


def test_run_log_accumulates_total_cost():
    log = RunLog()
    log.record("security", "claude-sonnet-4-6", 1000, 200, latency_ms=1200)
    log.record("docs", "claude-haiku-4-5-20251001", 500, 100, latency_ms=400)
    assert log.total_cost() > 0
    assert log.total_latency_ms() == 1200
