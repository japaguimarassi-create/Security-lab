from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from .teachers import TeacherAnswer, TeacherError


@dataclass(frozen=True)
class BrowserTeacherSpec:
    teacher_id: str
    model: str
    url: str
    allowed_domains: tuple[str, ...]
    input_selector: str
    submit_selector: str
    response_selector: str
    profile_dir: Path
    timeout_seconds: int = 120
    enabled: bool = True

    def __post_init__(self) -> None:
        parsed = urlparse(self.url)
        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("Browser teacher URL must use HTTPS")
        if parsed.username or parsed.password:
            raise ValueError("Credentials must not be embedded in browser teacher URLs")
        domains = {domain.lower().strip(".") for domain in self.allowed_domains}
        host = parsed.hostname.lower().strip(".")
        if not domains or host not in domains:
            raise ValueError("Browser teacher host must be explicitly allowlisted")
        if not self.teacher_id or not self.model:
            raise ValueError("teacher_id and model are required")
        if not all((self.input_selector, self.submit_selector, self.response_selector)):
            raise ValueError("Browser teacher selectors are required")
        if not 10 <= self.timeout_seconds <= 300:
            raise ValueError("timeout_seconds must be between 10 and 300")
        if not str(self.profile_dir).strip():
            raise ValueError("A dedicated persistent browser profile directory is required")


class BrowserTeacherClient:
    """Authorized Chromium adapter for provider sites with user-managed login profiles."""

    def __init__(self, spec: BrowserTeacherSpec) -> None:
        self.spec = spec

    async def ask(self, messages: list[dict[str, str]], max_tokens: int = 1024,
                  temperature: float = 0.4) -> TeacherAnswer:
        if not self.spec.enabled:
            raise TeacherError("Browser teacher is disabled")
        if not messages or messages[-1].get("role") != "user":
            raise ValueError("The final teacher message must be from the user")
        prompt = messages[-1].get("content", "").strip()
        if not prompt:
            raise ValueError("The final user message is empty")
        try:
            from playwright.async_api import async_playwright
        except ImportError as exc:
            raise RuntimeError('Install browser support with: pip install -e ".[browser]"') from exc

        started = time.monotonic()
        allowed = {domain.lower().strip(".") for domain in self.spec.allowed_domains}

        async with async_playwright() as playwright:
            context = await playwright.chromium.launch_persistent_context(
                user_data_dir=str(Path(self.spec.profile_dir).expanduser()),
                headless=True,
                accept_downloads=False,
            )

            async def guard(route):
                parsed = urlparse(route.request.url)
                host = (parsed.hostname or "").lower().strip(".")
                if parsed.scheme in {"data", "blob", "about"} or host in allowed:
                    await route.continue_()
                else:
                    await route.abort()

            await context.route("**/*", guard)
            page = context.pages[0] if context.pages else await context.new_page()
            try:
                await page.goto(
                    self.spec.url,
                    wait_until="domcontentloaded",
                    timeout=self.spec.timeout_seconds * 1000,
                )
                current_host = (urlparse(page.url).hostname or "").lower().strip(".")
                if current_host not in allowed:
                    raise TeacherError("Browser navigation left the configured domain allowlist")
                response_locator = page.locator(self.spec.response_selector)
                previous_count = await response_locator.count()
                await page.locator(self.spec.input_selector).fill(prompt)
                await page.locator(self.spec.submit_selector).click()
                await page.wait_for_function(
                    "({selector, previous}) => document.querySelectorAll(selector).length > previous",
                    arg={"selector": self.spec.response_selector, "previous": previous_count},
                    timeout=self.spec.timeout_seconds * 1000,
                )
                content = (await response_locator.last.inner_text()).strip()
                if not content:
                    raise TeacherError("Browser teacher returned an empty response")
            finally:
                await context.close()

        return TeacherAnswer(
            teacher_id=self.spec.teacher_id,
            model=self.spec.model,
            content=content,
            latency_seconds=time.monotonic() - started,
            created_at=time.time(),
            provider="chromium-authorized",
            capabilities=("general",),
            response_id=None,
        )
