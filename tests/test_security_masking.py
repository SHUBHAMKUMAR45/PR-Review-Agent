from src.security.masking import mask_secrets


def test_masks_anthropic_key():
    text = "here is my key sk-ant-api03-abcdefghijklmnopqrstuvwxyz123456 end"
    result = mask_secrets(text)
    assert "sk-ant" not in result
    assert "[REDACTED]" in result


def test_masks_github_token():
    text = "token: ghp_" + "a" * 36
    assert "[REDACTED]" in mask_secrets(text)


def test_leaves_normal_text_untouched():
    text = "this PR fixes the off-by-one bug in the loop"
    assert mask_secrets(text) == text
