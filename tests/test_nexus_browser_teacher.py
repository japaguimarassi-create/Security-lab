from pathlib import Path

import pytest

from klod.nexus.browser_teacher import BrowserTeacherSpec


def make_spec(**overrides):
    values = {
        "teacher_id": "provider-a",
        "model": "web-chat",
        "url": "https://chat.example.com",
        "allowed_domains": ("chat.example.com",),
        "input_selector": "textarea",
        "submit_selector": "button[type=submit]",
        "response_selector": ".assistant-message",
        "profile_dir": Path("data/browser/provider-a"),
    }
    values.update(overrides)
    return BrowserTeacherSpec(**values)


def test_browser_teacher_requires_https():
    with pytest.raises(ValueError, match="HTTPS"):
        make_spec(url="http://chat.example.com")


def test_browser_teacher_requires_explicit_domain_allowlist():
    with pytest.raises(ValueError, match="allowlisted"):
        make_spec(allowed_domains=("other.example.com",))


def test_browser_teacher_rejects_embedded_credentials():
    with pytest.raises(ValueError, match="Credentials"):
        make_spec(url="https://user:secret@chat.example.com")


def test_browser_teacher_accepts_dedicated_profile_and_selectors():
    spec = make_spec()
    assert spec.profile_dir == Path("data/browser/provider-a")
