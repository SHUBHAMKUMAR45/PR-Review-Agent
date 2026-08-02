from pydantic import BaseModel


class PullRequestWebhookPayload(BaseModel):
    action: str
    number: int
    repository_full_name: str
    base_sha: str
    head_sha: str

    @classmethod
    def from_github_payload(cls, payload: dict) -> "PullRequestWebhookPayload":
        pr = payload["pull_request"]
        return cls(
            action=payload["action"],
            number=payload["number"],
            repository_full_name=payload["repository"]["full_name"],
            base_sha=pr["base"]["sha"],
            head_sha=pr["head"]["sha"],
        )


class PushWebhookPayload(BaseModel):
    repository_full_name: str
    ref: str
    after_sha: str
    changed_paths: list[str]

    @classmethod
    def from_github_payload(cls, payload: dict) -> "PushWebhookPayload":
        paths: set[str] = set()
        for commit in payload.get("commits", []):
            paths.update(commit.get("added", []))
            paths.update(commit.get("modified", []))
        return cls(
            repository_full_name=payload["repository"]["full_name"],
            ref=payload["ref"],
            after_sha=payload["after"],
            changed_paths=sorted(paths),
        )
