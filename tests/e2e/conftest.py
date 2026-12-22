"""Pytest fixtures for 4-Portal End-to-End Browser Tests (Playwright Headless)."""

from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Generator

import pytest
from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright

ROOT_DIR = Path(__file__).resolve().parents[2]
FRONTEND_DIR = ROOT_DIR / "frontend"
BACKEND_URL = os.environ.get("E2E_BACKEND_URL", "http://localhost:8000")
FRONTEND_URL = os.environ.get("E2E_FRONTEND_URL", "http://localhost:3000")
CHROME_EXECUTABLE = os.environ.get(
    "E2E_CHROME_PATH",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
)


def _is_url_ready(url: str, timeout: float = 1.5) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return 200 <= resp.status < 500
    except Exception:
        return False


def _wait_until_ready(url: str, label: str, timeout_seconds: int = 45) -> None:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        if _is_url_ready(url):
            return
        time.sleep(0.5)
    raise RuntimeError(f"Timed out waiting for {label} at {url}")


def reset_demo_db() -> None:
    req = urllib.request.Request(f"{BACKEND_URL}/api/v1/admin/demo/reset", method="POST")
    with urllib.request.urlopen(req, timeout=15) as resp:
        assert resp.status == 200


@pytest.fixture(scope="session")
def e2e_servers() -> Generator[dict[str, str], None, None]:
    """Ensure Backend (:8000) and Frontend (:3000) are running for the E2E session."""
    procs: list[subprocess.Popen[bytes]] = []

    if not _is_url_ready(f"{BACKEND_URL}/health"):
        backend_proc = subprocess.Popen(
            [sys.executable, "-m", "backend.local_runner"],
            cwd=str(ROOT_DIR),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        procs.append(backend_proc)
        _wait_until_ready(f"{BACKEND_URL}/health", "FastAPI Backend")

    if not _is_url_ready(FRONTEND_URL):
        npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
        frontend_proc = subprocess.Popen(
            [npm_cmd, "run", "dev", "--", "--port", "3000"],
            cwd=str(FRONTEND_DIR),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        procs.append(frontend_proc)
        _wait_until_ready(FRONTEND_URL, "Vite Frontend")

    yield {"backend": BACKEND_URL, "frontend": FRONTEND_URL}

    # Restore clean demo state when leaving session
    try:
        reset_demo_db()
    except Exception:
        pass

    for proc in reversed(procs):
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


@pytest.fixture(scope="session")
def pw_browser(e2e_servers: dict[str, str]) -> Generator[Browser, None, None]:
    """Launch headless Chromium (using installed Chrome when available)."""
    with sync_playwright() as p:
        launch_kwargs: dict = {"headless": True, "args": ["--no-sandbox"]}
        if Path(CHROME_EXECUTABLE).exists():
            launch_kwargs["executable_path"] = CHROME_EXECUTABLE
        browser = p.chromium.launch(**launch_kwargs)
        yield browser
        browser.close()


@pytest.fixture()
def clean_context(pw_browser: Browser) -> Generator[tuple[BrowserContext, list[str], list[str]], None, None]:
    """Provide an isolated BrowserContext + reset DB + attach 5xx/pageerror guards."""
    reset_demo_db()
    context = pw_browser.new_context(viewport={"width": 1366, "height": 860})
    http_500s: list[str] = []
    page_errors: list[str] = []

    def attach(page: Page) -> None:
        page.on(
            "response",
            lambda res: http_500s.append(f"{res.status} {res.url}") if res.status >= 500 else None,
        )
        page.on("pageerror", lambda err: page_errors.append(str(err)))

    context.on("page", attach)
    yield context, http_500s, page_errors
    context.close()
    assert http_500s == [], f"Unexpected HTTP 5xx responses: {http_500s}"
    assert page_errors == [], f"Uncaught JS page errors: {page_errors}"


def login_via_ui(page: Page, email: str, password: str = "123456") -> None:
    """Log into a role through /login and wait for session hydration."""
    page.goto(f"{FRONTEND_URL}/login", wait_until="networkidle")
    page.locator('input[type="email"]').fill(email)
    page.locator('input[type="password"]').fill(password)
    page.get_by_role("button", name="Đăng nhập").click()
    page.wait_for_timeout(1200)
