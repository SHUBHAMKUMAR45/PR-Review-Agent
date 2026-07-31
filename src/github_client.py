import httpx

from src.contracts import Review

MARKER = "<!-- pr-review-agent:summary -->"
API_BASE = "https://api.github.com"


class GitHubClient:
    def __init__(self, token: str, owner: str, repo: str, http_client: httpx.AsyncClient | None = None):
        self._headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        self._base = f"{API_BASE}/repos/{owner}/{repo}"
        self._client = http_client or httpx.AsyncClient()

    async def aclose(self) -> None:
        await self._client.aclose()

    async def get_diff(self, pr_number: int) -> str:
        resp = await self._client.get(
            f"{self._base}/pulls/{pr_number}",
            headers={**self._headers, "Accept": "application/vnd.github.v3.diff"},
        )
        resp.raise_for_status()
        return resp.text

    async def _find_existing_comment_id(self, pr_number: int) -> int | None:
        resp = await self._client.get(f"{self._base}/issues/{pr_number}/comments", headers=self._headers)
        resp.raise_for_status()
        for comment in resp.json():
            if MARKER in comment.get("body", ""):
                return comment["id"]
        return None

    def _build_summary_body(self, review: Review, cost_usd: float, latency_ms: int) -> str:
        lines = [MARKER, f"### PR Review Agent -- {len(review.findings)} finding(s)", ""]
        for f in sorted(review.findings, key=lambda x: x.file_path):
            lines.append(
                f"- **[{f.severity.value.upper()}]** `{f.file_path}:{f.line_start}` -- "
                f"{f.summary} ({f.agent_type.value}, confidence {f.confidence:.2f})"
            )
        if not review.findings:
            lines.append("- No findings.")
        lines.append("")
        lines.append(
            f"_Reviewed by 4 agents | ${cost_usd:.4f} | {latency_ms / 1000:.1f}s | "
            f"overall confidence {review.overall_confidence:.2f}_"
        )
        return "\n".join(lines)

    async def post_or_update_summary(self, pr_number: int, review: Review, cost_usd: float, latency_ms: int) -> None:
        # Idempotency (FR5): issue comments are editable via PATCH, unlike
        # submitted PR reviews (no API to edit/delete those after
        # submission) -- so the human-readable summary lives here, where
        # "update instead of duplicate" is actually achievable.
        body = self._build_summary_body(review, cost_usd, latency_ms)
        existing_id = await self._find_existing_comment_id(pr_number)
        if existing_id is not None:
            resp = await self._client.patch(
                f"{self._base}/issues/comments/{existing_id}", headers=self._headers, json={"body": body},
            )
        else:
            resp = await self._client.post(
                f"{self._base}/issues/{pr_number}/comments", headers=self._headers, json={"body": body},
            )
        resp.raise_for_status()

    async def submit_review(self, pr_number: int, commit_sha: str, review: Review) -> None:
        # This DOES create a new review object every run -- GitHub has no
        # API to edit or delete a submitted review, only dismiss it (which
        # doesn't remove the comments). Expect one review per run in the
        # PR's history; that's normal for automated checks and is why the
        # editable summary above is the primary readable surface, not this.
        event = "REQUEST_CHANGES" if review.action == "request_changes" else "COMMENT"
        comments = [
            {
                "path": f.file_path, "line": f.line_start,
                "body": f"**[{f.severity.value.upper()}]** {f.summary}\n\n{f.rationale}",
            }
            for f in review.findings
        ]
        resp = await self._client.post(
            f"{self._base}/pulls/{pr_number}/reviews",
            headers=self._headers,
            json={"commit_id": commit_sha, "event": event, "comments": comments},
        )
        if resp.status_code == 422:
            # A finding likely referenced a line outside the diff hunk --
            # GitHub rejects the WHOLE batch, not just that one comment.
            # Fall back to the event with no inline comments rather than
            # losing the review outcome entirely; full detail is still in
            # the editable summary comment above.
            resp = await self._client.post(
                f"{self._base}/pulls/{pr_number}/reviews",
                headers=self._headers,
                json={
                    "commit_id": commit_sha, "event": event,
                    "body": "Inline comments omitted -- see the summary comment above for full findings.",
                },
            )
        resp.raise_for_status()
