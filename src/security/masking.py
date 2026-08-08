import re

_PATTERNS = [
    re.compile(r"sk-ant-[A-Za-z0-9\-_]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{36,}"),
    re.compile(r"gh[oprsu]_[A-Za-z0-9]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
]


def mask_secrets(text: str) -> str:
    import os
    masked = text
    for env_var in ["MISTRAL_API_KEY", "ANTHROPIC_API_KEY", "GITHUB_TOKEN"]:
        val = os.environ.get(env_var)
        if val and len(val) > 8:
            masked = masked.replace(val, "[REDACTED]")
    for pattern in _PATTERNS:
        masked = pattern.sub("[REDACTED]", masked)
    return masked
