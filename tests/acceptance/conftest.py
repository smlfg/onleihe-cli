"""Gemeinsame Helfer für die Akzeptanztests gegen den Fake-Server."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
HARNESS = REPO / "tests" / "harness"
FIXTURES = "tests/fixtures/ux"
SCRATCH = REPO / "scratch" / "tmp"

if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

from fake_server import FakeServer  # noqa: E402
from ux_session import PtySession, strip_ansi  # noqa: E402
from ux_spec import FormStep, Route, UxSpec, parse  # noqa: E402

TOOL = [sys.executable, "-m", "onleihe"]
DEFAULT_LIBRARY = "Stadtbibliothek Heilbronn"
OID = "6964fc789d468a92eb935aa1"
LID = "6964fc789d468a92eb935aa2"
UID = "000000000000000000000001"
PID = "000000000000000000000002"
KNOWN_PRODUCT = "67092f9be0c0253d151151e7"
UNKNOWN_PRODUCT = "000000000000000000000000"


@dataclass
class Result:
    returncode: int
    stdout: str
    stderr: str

    @property
    def combined(self) -> str:
        return self.stdout + self.stderr


class Workdir:
    def __init__(self, path: Path):
        self.path = path

    def env(self, server: FakeServer, extra: dict[str, str] | None = None) -> dict[str, str]:
        home = self.path / "home"
        config = self.path / "config"
        state = self.path / "state"
        cache = self.path / "cache"
        for directory in (home, config, state, cache, SCRATCH):
            directory.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ)
        env.update(
            {
                "HOME": str(home),
                "XDG_CONFIG_HOME": str(config),
                "XDG_STATE_HOME": str(state),
                "XDG_CACHE_HOME": str(cache),
                "TMPDIR": str(SCRATCH),
                "ONLEIHE_API_BASE_URL": server.base_url,
                "ONLEIHE_HEUTE": "2026-12-06",
                "PYTHONPATH": os.pathsep.join(
                    [str(REPO / "src"), str(REPO), str(HARNESS)]
                ),
                "ACCEPTANCE_SANDBOX": "1",
                "ACCEPTANCE_NET_LOG": str(self.path / "netz.log"),
                "NO_COLOR": "1",
                "PYTHONIOENCODING": "utf-8",
                "COLUMNS": "120",
                "TERM": "xterm-256color",
            }
        )
        env.pop("ONLEIHE_USER", None)
        env.pop("ONLEIHE_PASSWORD", None)
        if extra:
            env.update({str(key): str(value) for key, value in extra.items()})
        return env


@pytest.fixture
def workdir():
    SCRATCH.mkdir(parents=True, exist_ok=True)
    path = Path(tempfile.mkdtemp(prefix="acceptance-onleihe-", dir=str(SCRATCH)))
    try:
        yield Workdir(path)
    finally:
        shutil.rmtree(path, ignore_errors=True)


def route(
    method: str,
    path: str,
    response: str = "",
    *,
    status: int = 200,
    content_type: str = "application/json; charset=utf-8",
    query_contains: str | None = None,
) -> Route:
    return Route(
        method=method,
        path=path,
        response=response,
        status=status,
        content_type=content_type,
        query_contains=query_contains,
    )


def fixture(name: str) -> str:
    return f"{FIXTURES}/{name}"


def base_routes() -> list[Route]:
    return [
        route(
            "GET",
            "/management/v1/auth/domains",
            fixture("domains_heilbronnfranken.json"),
            query_contains="host=heilbronnfranken.onleihe.de",
        ),
        route(
            "GET",
            "/user-application/v2/auth/libraries",
            fixture("bibliotheken_heilbronnfranken.json"),
            query_contains=f"onleiheIds={OID}",
        ),
        route(
            "GET",
            f"/user-application/v1/auth/libraries/{LID}/login-method",
            fixture("login_methode_upa.json"),
        ),
        route(
            "POST",
            "/user-application/v1/auth/login",
            fixture("login_synthetisch.json"),
        ),
        route(
            "GET",
            f"/ui/v2/pages/library/{LID}/my-account",
            fixture("my_account.json"),
        ),
        route("GET", "/ui/v2/pages/my-media", fixture("my_media_synthetisch.json")),
    ]


def make_spec(routes: list[Route] | None = None, formsteps: list[FormStep] | None = None) -> UxSpec:
    return UxSpec(
        meta={"tool": "onleihe", "base_url_env": "ONLEIHE_API_BASE_URL"},
        routes=list(routes or []),
        formsteps=list(formsteps or []),
    )


def search_pages_formsteps() -> list[FormStep]:
    """Zwei echte, live mitgeschnittene Suchseiten (Seite 1 und Seite 2)."""
    return [
        FormStep(
            id="suche_seite1",
            method="POST",
            path=f"/ui/v1/onleihe/{OID}/search",
            response=fixture("suche_gesang_seite1.json"),
        ),
        FormStep(
            id="suche_seite2",
            method="POST",
            path=f"/ui/v1/onleihe/{OID}/search",
            response=fixture("suche_gesang_seite2.json"),
        ),
    ]


def document_spec() -> UxSpec:
    return parse(REPO / "docs" / "UX.md")


def run_cli(
    work: Workdir,
    server: FakeServer,
    args: list[str],
    *,
    input_text: str | None = None,
    tty: bool = False,
    extra_env: dict[str, str] | None = None,
    timeout: float = 30.0,
) -> Result:
    env = work.env(server, extra_env)
    command = TOOL + list(args)
    if tty:
        process = PtySession(command, env=env, cwd=REPO)
        try:
            if input_text:
                for line in input_text.splitlines():
                    process.send_line(line)
            code = process.wait_exit(timeout)
            output = strip_ansi(process.transcript)
        finally:
            process.close()
        return Result(code if code is not None else -1, output, "")

    try:
        completed = subprocess.run(
            command,
            cwd=str(REPO),
            env=env,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        return Result(124, exc.stdout or "", f"Timeout nach {timeout}s")
    return Result(completed.returncode, completed.stdout, completed.stderr)


def run_pty_steps(
    work: Workdir,
    server: FakeServer,
    args: list[str],
    steps: list[tuple[str, str]],
    *,
    extra_env: dict[str, str] | None = None,
    timeout: float = 30.0,
) -> Result:
    env = work.env(server, extra_env)
    process = PtySession(TOOL + list(args), env=env, cwd=REPO)
    try:
        for pattern, answer in steps:
            if not process.expect(pattern, timeout=15):
                raise AssertionError(
                    f"Prompt {pattern!r} nicht erschienen. Bisher:\n"
                    + strip_ansi(process.transcript)
                )
            process.send_line(answer)
        code = process.wait_exit(timeout)
        output = strip_ansi(process.transcript)
    finally:
        process.close()
    return Result(code if code is not None else -1, output, "")


def setup_verbund(
    work: Workdir,
    server: FakeServer,
    library: str = DEFAULT_LIBRARY,
    *,
    extra_env: dict[str, str] | None = None,
) -> Result:
    return run_cli(
        work,
        server,
        ["verbund", "heilbronnfranken", "--bibliothek", library],
        extra_env=extra_env,
    )


def setup_login(
    work: Workdir,
    server: FakeServer,
    library: str = DEFAULT_LIBRARY,
) -> Result:
    return run_cli(
        work,
        server,
        ["login", "--verbund", "heilbronnfranken", "--bibliothek", library],
        extra_env={
            "ONLEIHE_USER": "testausweis",
            "ONLEIHE_PASSWORD": "geheim",
        },
    )


def parse_json_stdout(result: Result) -> dict:
    text = result.stdout.strip()
    if not text:
        text = strip_ansi(result.combined).strip()
    return json.loads(text)


def json_positions(args: list[str]) -> tuple[list[str], list[str]]:
    return ["--json", *args], [*args, "--json"]
