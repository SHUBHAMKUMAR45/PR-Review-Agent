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
