"""The bundled skill's scripts (render.py, check_setup.py): preflight, secrets, exit codes, setup checks.

A port of the standalone skill's tests/e2e.py. The real yamlreel is a shim in $YAMLREEL_BIN that runs this checkout, so
the skill never reaches the user's own yamlreel or venv. Real renders are one 1 s card at preview size.
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from yamlreel.skillbundle import skill_dir

ROOT = Path(__file__).resolve().parent.parent
SKILL = skill_dir()
SCRIPTS = SKILL / "scripts"
RENDER = SCRIPTS / "render.py"
CHECK = SCRIPTS / "check_setup.py"

sys.dont_write_bytecode = True  # importing the bundled scripts must not leave __pycache__ in the source tree
sys.path.insert(0, str(SCRIPTS))
import check_setup  # noqa: E402
import render as render_mod  # noqa: E402

GOOD_SPEC = ("theme: midnight\nformats: [square]\nmeta:\n  title: Greeting\nscenes:\n"
             "  - type: title\n    title: Hello\n    seconds: 1\n")
NARRATED_SPEC = GOOD_SPEC.replace("    seconds: 1\n", "    seconds: 1\n    narration: Hello there.\n")
needs_sh = pytest.mark.skipif(sys.platform == "win32", reason="shell fakes need /bin/sh")


@pytest.fixture(scope="module")
def shim(tmp_path_factory) -> Path:
    """`yamlreel` as a shell script that runs this checkout with the interpreter running the tests."""
    path = tmp_path_factory.mktemp("shim") / "yamlreel"
    path.write_text(f'#!/bin/sh\nPYTHONPATH="{ROOT}" PYTHONDONTWRITEBYTECODE=1 exec "{sys.executable}" -m yamlreel "$@"\n',
                    encoding="utf-8")
    path.chmod(0o755)
    return path


@pytest.fixture
def env(shim, tmp_path, monkeypatch) -> dict[str, str]:
    """The environment of every subprocess (and of this process, so in-process calls see the same one)."""
    values = {
        "YAMLREEL_BIN": str(shim),
        "YAMLREEL_VENV": str(tmp_path / "no-venv"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "XDG_CONFIG_HOME": str(tmp_path / "xdg"),
        "YAMLREEL_CONFIG": str(tmp_path / "no-config.yaml"),
    }
    for k, v in values.items():
        monkeypatch.setenv(k, v)
    return values


def run(args: list[str], cwd: Path, extra: dict[str, str | None] | None = None) -> subprocess.CompletedProcess:
    """Run python on args; an `extra` value of None removes that variable."""
    full = dict(os.environ)
    for k, v in (extra or {}).items():
        if v is None:
            full.pop(k, None)
        else:
            full[k] = v
    return subprocess.run([sys.executable, *args], cwd=str(cwd), capture_output=True, text=True, env=full)


def result_of(proc: subprocess.CompletedProcess) -> dict:
    lines = [ln for ln in proc.stdout.splitlines() if ln.startswith("RESULT ")]
    assert lines, f"no RESULT line in stdout:\n{proc.stdout}\n{proc.stderr}"
    return json.loads(lines[-1][len("RESULT "):])


def fake_yamlreel(path: Path, version: str = "yamlreel 0.3.7", story: bool = True, contact: bool = True,
                  validate: bool = True, slow: bool = False, skill_path: Path | None = None) -> Path:
    """A shell stand-in for yamlreel. slow=True makes real validate/render calls sleep (probe calls still pass)."""
    lines = ["#!/bin/sh", 'case "$1" in', f'  --version) echo "{version}";;', f"  story) exit {0 if story else 2};;"]
    lines.append(f'  render) if [ "$2" = "--help" ]; then echo "usage: render {"--contact-frames" if contact else ""}"; exit 0; fi')
    lines.append("    sleep 30;;" if slow else "    exit 1;;")
    lines.append(f'  validate) case "$2" in *yamlreel-probe-*) exit {0 if validate else 1};; esac')
    lines.append("    sleep 30;;" if slow else "    exit 0;;")
    if skill_path is not None:
        lines.append(f'  skill) echo "{skill_path}"; exit 0;;')
    else:
        lines.append("  skill) exit 2;;")
    lines.append("esac")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.chmod(0o755)
    return path


def path_without_yamlreel() -> str:
    """$PATH minus every folder that holds a yamlreel executable."""
    keep = [d for d in os.environ.get("PATH", "").split(os.pathsep) if d and not (Path(d) / "yamlreel").exists()]
    return os.pathsep.join(keep)


def secret_cases() -> list[tuple[str, str]]:
    """(label, text). Built from pieces so this file never holds a real-looking token."""
    return [
        ("aws", "AKIA" + "ABCDEFGHIJKLMNOP"),
        ("sk", "sk-" + "a1B2" * 6),
        ("sk-proj", "sk-proj-" + "a1_B2-" * 5),
        ("github ghp", "ghp_" + "a" * 24),
        ("github gho", "gho_" + "b" * 24),
        ("github ghs", "ghs_" + "c" * 24),
        ("github pat", "github_pat_" + "11ABC"),
        ("google", "AIza" + "x" * 35),
        ("stripe sk_live", "sk_live_" + "a1" * 8),
        ("stripe rk_live", "rk_live_" + "b2" * 8),
        ("gitlab", "glpat-" + "abc123"),
        ("slack xoxb", "xoxb-" + "123"),
        ("slack xoxa", "xoxa-" + "123"),
        ("slack xoxr", "xoxr-" + "123"),
        ("jwt", "eyJhbGciOiJIUzI1NiJ9" + "." + "eyJzdWIiOiIxMjM0NTY3ODkwIn0"),
        ("private key", "-----BEGIN " + "RSA PRIVATE KEY-----"),
        ("password assignment", "password: hunter2xyz"),
        ("token assignment", "token = abc123def456"),
        ("api key assignment", "api_key: \"" + "k3y" * 4 + "\""),
        ("secret assignment", "secret: s3cr3t-value"),
        ("django SECRET_KEY", "SECRET_KEY = 'django-insecure-x9k2m4p7q1'"),
        ("AWS_SECRET_ACCESS_KEY", "AWS_SECRET_ACCESS_KEY=" + "wJalrXUtnFEMI/K7MDENG/bPxRfiCY"),
        ("bearer", "Authorization: Bearer " + "abcdef0123456789abcdef"),
        ("DATABASE_URL with creds", "DATABASE_URL=postgres://admin:s3cr3tpw@db.internal:5432/app"),
        ("escaped quotes", 'password: \\"hunter2xyz\\"'),
        ("single quotes (doubled once embedded in YAML)", "password: 'hunter2xyz'"),
        ("OPENAI_API_KEY", "OPENAI_API_KEY=" + "abc123def456ghi789"),
        ("client_secret", "client_secret: abc123def456"),
        ("GITHUB_TOKEN", "GITHUB_TOKEN=abc123def456ghi"),
        ("quoted value with spaces", 'password: "correct horse battery"'),
        ("URL with empty user", "redis://:s3cr3tpw@cache.internal:6379/0"),
        ("basic auth", "Authorization: Basic " + "dXNlcjpwYXNzd29yZDEyMzQ1"),
        ("lowercase $var is not a reference", "password: $hunter2"),
        ("short password", "password: hunter2"),
        ("stripe test", "sk_test_" + "a1" * 6),
        ("huggingface", "hf_" + "aB3" * 11),
        ("npm", "npm_" + "aB3" * 12),
        ("slack app", "xapp-1-A0123"),
        ("sendgrid", "SG." + "a" * 22 + "." + "b" * 22),
    ]


PROSE = ["The token: refresh it", "Never share your secret: keep it safe", "disk-based caching of the layer-cache-key-x",
         "a password manager", "tokens: reused", "api key rotation: monthly", "sk-short", "secret: rate-limiting",
         "Secret: hyphen-ated words are prose", "Bearer authentication", "the auth: layer", "token: refresh_flow",
         "auth: x9f8a7b6c5d4", "pwd=hunter2"]
PLACEHOLDERS = ["api_key: \"YOUR_KEY\"", "api_key = <your key>", "token: xxx", "password: ...", "password: ${DB_PASSWORD}",
                "password: $DB_PASSWORD", "SECRET_KEY=MY_SECRET_NAME", "Authorization: Bearer YOUR_TOKEN_HERE_PLEASE",
                "DATABASE_URL=postgres://user:${DB_PASS}@db/app", "DATABASE_URL=postgres://user:<password>@db/app",
                "api_key: ****", "http://localhost:8080/path@x"]
CODE_LINES = [
    "password = getpass.getpass()", 'password = input("Password: ")', 'password = os.environ["DB_PASSWORD"]',
    "authenticate(request, username=username, password=password)", "password=hashed_password",
    "def check(password: str) -> bool:", "password: Optional[str] = None", 'password = "password"',
    "pwd = os.getcwd()", "pwd=$(pwd)", 'pwd_context = CryptContext(schemes=["bcrypt"])',
    "token_bucket = TokenBucket(capacity=10, refill_rate=5)", "token = tokenizer.encode(text)[0]",
    "secret_number = random.randint(1, 100)", 'api_key_header = APIKeyHeader(name="X-API-Key")',
    'auth_router = APIRouter(prefix="/auth")', 'token_url="/token"', 'password_hash: "bcrypt"',
    'secret_sauce: "consistency"', 'author="Lovelace"', 'authority: "https://login.example.com/tenant"',
    'authorizer = Authorizer(policy="admin")', "access_key = boto3.Session().get_credentials().access_key",
]


# --- preflight and secrets ------------------------------------------------------------------------------------

def test_preflight_refusals_and_passes(env, tmp_path):
    proj, other = tmp_path / "proj", tmp_path / "elsewhere"
    proj.mkdir()
    other.mkdir()

    def spec(name: str, text: str, where: Path = proj) -> Path:
        p = where / name
        p.write_text(text, encoding="utf-8")
        return p

    r = run([str(RENDER), str(spec("out.yaml", GOOD_SPEC, other)), "--stage", "preview"], proj)
    assert r.returncode == 2 and result_of(r)["ok"] is False, r.stderr
    r = run([str(RENDER), str(spec("todo.yaml", GOOD_SPEC.replace("Hello", "TODO fix"))), "--stage", "preview"], proj)
    assert r.returncode == 2, r.stderr
    good = str(spec("good.yaml", GOOD_SPEC))
    r = run([str(RENDER), good, "--stage", "preview", "--voice-url", "https://api.example.com/mcp/"], proj)
    assert r.returncode == 2, r.stderr
    r = run([str(RENDER), good, "--stage", "preview", "--out", str(other / "o")], proj)
    assert r.returncode == 2, r.stderr
    r = run([str(RENDER), str(spec("todo2.yaml", GOOD_SPEC + "# TODO later\n")), "--stage", "preview"], proj)
    assert r.returncode == 0, f"a TODO in a comment must pass: {r.stderr}"


@pytest.mark.parametrize("label,secret", secret_cases(), ids=[c[0] for c in secret_cases()])
def test_secret_is_refused(env, tmp_path, label, secret):
    assert render_mod.find_secret(secret), f"{label} not flagged: {secret!r}"
    p = tmp_path / "secret.yaml"
    p.write_text(GOOD_SPEC.replace("title: Hello", "title: Hello\n    subtitle: '%s'" % secret.replace("'", "''")),
                 encoding="utf-8")
    r = run([str(RENDER), str(p), "--stage", "preview"], tmp_path)
    assert r.returncode == 2, r.stderr
    assert "possible secret" in r.stderr
    assert result_of(r)["ok"] is False


def test_doubled_single_quotes_are_flagged():
    assert render_mod.find_secret("subtitle: 'password: " + "''hunter2xyz''" + "'")


@pytest.mark.parametrize("text", PLACEHOLDERS)
def test_placeholders_are_not_flagged(text):
    assert not render_mod.find_secret(text)


@pytest.mark.parametrize("text", PROSE)
def test_prose_is_not_flagged(env, tmp_path, text):
    spec = tmp_path / "prose.yaml"
    spec.write_text(GOOD_SPEC.replace("Hello", text.replace('"', "'")), encoding="utf-8")
    render_mod.preflight(spec, tmp_path / "out", None, tmp_path)  # raises Refused when it is wrongly refused


def test_code_lines_are_not_flagged(env, tmp_path):
    for line in CODE_LINES:
        assert not render_mod.find_secret(line), f"code line flagged: {line!r}"
    block = "theme: midnight\nformats: [square]\nscenes:\n  - type: code\n    code: |\n" + "".join(
        f"      {line}\n" for line in CODE_LINES)
    spec = tmp_path / "code.yaml"
    spec.write_text(block, encoding="utf-8")
    render_mod.preflight(spec, tmp_path / "out", None, tmp_path)


def test_placeholder_spec_renders(env, tmp_path):
    p = tmp_path / "ph.yaml"
    p.write_text(GOOD_SPEC.replace("title: Hello", "title: Hello\n    subtitle: 'api_key = \"YOUR_KEY\"'"), encoding="utf-8")
    r = run([str(RENDER), str(p), "--stage", "preview"], tmp_path)
    assert r.returncode == 0, r.stderr


def test_path_escapes(env, tmp_path):
    proj, other = tmp_path / "proj", tmp_path / "other"
    proj.mkdir()
    other.mkdir()
    (other / "x.yaml").write_text(GOOD_SPEC, encoding="utf-8")
    (proj / "link.yaml").symlink_to(other / "x.yaml")
    r = run([str(RENDER), "link.yaml", "--stage", "preview"], proj)
    assert r.returncode == 2, r.stderr
    (proj / "good.yaml").write_text(GOOD_SPEC, encoding="utf-8")
    (proj / "outlink").symlink_to(other, target_is_directory=True)
    r = run([str(RENDER), "good.yaml", "--stage", "preview", "--out", "outlink/o"], proj)
    assert r.returncode == 2 and not (other / "o").exists(), r.stderr
    (proj / "sub").mkdir()
    r = run([str(RENDER), "sub/../../" + other.name + "/x.yaml", "--stage", "preview"], proj)
    assert r.returncode == 2, r.stderr
    r = run([str(RENDER), "good.yaml", "--stage", "preview", "--out", "sub/../../escape"], proj)
    assert r.returncode == 2, r.stderr


@pytest.mark.parametrize("where", [Path.home(), Path("/")], ids=["home", "root"])
def test_refuses_home_and_root(env, where):
    r = run([str(RENDER), "nonexistent.yaml", "--stage", "preview"], where)
    assert r.returncode == 2 and "home or the filesystem root" in r.stderr, r.stderr
    assert result_of(r)["ok"] is False


def test_usage_errors(env, tmp_path):
    (tmp_path / "good.yaml").write_text(GOOD_SPEC, encoding="utf-8")
    for bad in (["good.yaml", "--contact-frames", "0"], ["good.yaml", "--contact-frames", "9"],
                ["good.yaml", "--contact-frames", "x"], ["good.yaml", "--stage", "bogus"], []):
        r = run([str(RENDER), *bad], tmp_path)
        assert r.returncode == 4, f"{bad}: {r.stderr}"
        res = result_of(r)
        assert res["ok"] is False and res["stage"] == "usage", res
    assert not (tmp_path / "out").exists(), "usage errors must not create output"
    r = run([str(RENDER), "good.yaml", "--stage", "preview", "--contact-frames", "2"], tmp_path)
    assert r.returncode == 0, r.stderr


def test_default_out_is_next_to_spec(env, tmp_path):
    for slug in ("a", "b"):
        (tmp_path / slug).mkdir()
        (tmp_path / slug / "spec.yaml").write_text(GOOD_SPEC, encoding="utf-8")
        r = run([str(RENDER), f"{slug}/spec.yaml", "--stage", "preview"], tmp_path)
        assert r.returncode == 0, r.stderr
        res = result_of(r)
        assert all(str(tmp_path / slug / "out") in info["video"] for info in res["formats"].values()), res
    assert not (tmp_path / "yamlreel-output").exists()
    assert (tmp_path / "a" / "out" / "render-log.txt").is_file() and (tmp_path / "b" / "out" / "render-log.txt").is_file()


@needs_sh
def test_subprocess_failures(env, tmp_path):
    (tmp_path / "good.yaml").write_text(GOOD_SPEC, encoding="utf-8")
    slow = fake_yamlreel(tmp_path / "slow.sh", slow=True)
    r = run([str(RENDER), "good.yaml", "--stage", "preview"], tmp_path,
            {"YAMLREEL_BIN": str(slow), "YAMLREEL_RENDER_TIMEOUT": "2"})
    assert r.returncode == 1 and "timed out" in r.stderr, r.stderr
    assert result_of(r)["ok"] is False
    noexec = tmp_path / "noexec"
    noexec.write_text("x", encoding="utf-8")
    noexec.chmod(0o644)
    only_noexec = {"YAMLREEL_BIN": str(noexec), "PATH": path_without_yamlreel()}
    r = run([str(RENDER), "good.yaml", "--stage", "preview"], tmp_path, only_noexec)
    assert r.returncode == 1 and "no usable yamlreel (wrong version or missing features)" in r.stderr, r.stderr
    r = run([str(RENDER), "good.yaml", "--stage", "preview"], tmp_path, {"YAMLREEL_BIN": None, "PATH": path_without_yamlreel()})
    assert r.returncode == 1 and "yamlreel not found" in r.stderr, r.stderr
    assert result_of(r)["ok"] is False
    done = render_mod.run_yamlreel([str(noexec), "validate", "x"], render_mod.Logger(None))
    assert done.returncode == 1 and "cannot run yamlreel" in done.stderr, done
    (tmp_path / "afile").write_text("x", encoding="utf-8")
    r = run([str(RENDER), "good.yaml", "--stage", "preview", "--out", "afile/sub"], tmp_path)
    assert r.returncode == 1 and "cannot create output folder" in r.stderr, r.stderr
    assert result_of(r)["ok"] is False


@pytest.mark.parametrize("value,expected", [("1", 3600), ("0", 3600), ("-5", 3600), ("abc", 3600), ("", 3600),
                                            ("2", 2), ("90", 90)])
def test_timeout_env_fallback(monkeypatch, value, expected):
    monkeypatch.setenv("YAMLREEL_RENDER_TIMEOUT", value)
    assert render_mod.timeout_for(3600) == expected
    monkeypatch.delenv("YAMLREEL_RENDER_TIMEOUT")
    assert render_mod.timeout_for(120) == 120


BAD_VOICE_URLS = ["http://127.0.0.1@evil.example.com/mcp/", "http://evil.example.com\\@127.0.0.1/mcp/",
                  "http://localhost.evil.example.com/mcp/", "http://127.0.0.1:99999/mcp/", "http://127.0.0.1/ x",
                  "ftp://127.0.0.1/mcp/", "http://u:hunter2pw@evil.example.com/mcp/",
                  "http://alice:hunter2pw@127.0.0.1:9/mcp/", "http://alice@127.0.0.1:9/mcp/",
                  "http://:hunter2pw@localhost:9/mcp/", "https://alice:hunter2pw@[::1]:9/mcp/"]


def test_voice_url(env, tmp_path):
    (tmp_path / "narrated.yaml").write_text(NARRATED_SPEC, encoding="utf-8")
    for bad in BAD_VOICE_URLS:
        r = run([str(RENDER), "narrated.yaml", "--stage", "preview", "--voice-url", bad], tmp_path)
        assert r.returncode == 2, f"{bad!r}: {r.stderr}"
        everything = r.stderr + r.stdout
        assert "hunter2pw" not in everything and "alice" not in everything, f"credentials leaked: {everything}"
        assert result_of(r)["ok"] is False
    assert not (tmp_path / "out").exists(), "a refused voice url must not create output or a log"
    assert render_mod.scrub("boom http://alice:hunter2pw@host/x") == "boom http://***@host/x"
    assert "hunter2pw" not in render_mod.result_line("x", False, ["http://alice:hunter2pw@host/x"], {}, None)
    # a local URL without credentials passes preflight (nothing listens on port 9, so the render itself may fail)
    r = run([str(RENDER), "narrated.yaml", "--stage", "preview", "--voice-url", "http://127.0.0.1:9/mcp/"], tmp_path)
    assert r.returncode in (0, 1), r.stderr


def test_warning_blocks_final(env, tmp_path):
    long_stat = ("theme: midnight\nformats: [square]\nscenes:\n  - type: stat\n"
                 '    value: "12,345,678,901 requests"\n    label: x\n    seconds: 2\n')
    p = tmp_path / "warn.yaml"
    p.write_text(long_stat, encoding="utf-8")
    r = run([str(RENDER), str(p), "--stage", "all"], tmp_path)
    assert r.returncode == 3, f"{r.stdout}\n{r.stderr}"
    res = result_of(r)
    assert not res["ok"] and res["warnings"], res
    assert not (tmp_path / "out" / "final").exists(), "final must not run"
    r = run([str(RENDER), str(p), "--stage", "all", "--allow-warnings"], tmp_path)
    assert r.returncode == 0, r.stderr


# --- check_setup.py ---------------------------------------------------------------------------------------------

def test_check_setup_passes(env, tmp_path):
    r = run([str(CHECK), "--json"], tmp_path)
    data = json.loads(r.stdout)
    assert r.returncode == 0 and data["ok"], r.stdout
    names = {c["name"]: c for c in data["checks"]}
    assert names["features"]["ok"] and names["smoke-render"]["ok"], names
    assert names["skill-copy"]["ok"] and not names["skill-copy"].get("warning"), names["skill-copy"]
    # an empty YAMLREEL_FONT_DIR adds nothing: the system fonts are still searched, and the smoke render rules
    empty = tmp_path / "empty-fonts"
    empty.mkdir()
    r = run([str(CHECK), "--json"], tmp_path, {"YAMLREEL_FONT_DIR": str(empty)})
    assert r.returncode == 0 and json.loads(r.stdout)["ok"], r.stdout


def test_check_setup_units(tmp_path, monkeypatch):
    assert check_setup.VERSION_SPEC == ">=0.3.7" and check_setup.PIN == "yamlreel[ffmpeg]>=0.3.7"
    monkeypatch.setenv("YAMLREEL_FONT_DIR", str(tmp_path))
    dirs = check_setup.font_dirs()
    assert dirs[0] == tmp_path and len(dirs) > 1
    for f in check_setup.FONTS:
        (tmp_path / f).write_text("x", encoding="utf-8")
    found, missing = check_setup.find_fonts()
    assert not missing and len(found) == len(check_setup.FONTS)
    checks = [check_setup.check("fonts", False, "missing x", "fix it"), check_setup.check("ffmpeg", False, "none", "fix"),
              check_setup.check("python", False, "none", "fix"), check_setup.check("smoke-render", True, "ok")]
    check_setup.downgrade_when_smoke_passes(checks)
    assert [c["ok"] for c in checks] == [True, True, False, True]
    assert checks[0]["warning"] and checks[0]["fix"] == "fix it"
    failed = [check_setup.check("fonts", False, "missing x", "fix it"), check_setup.check("smoke-render", False, "bad")]
    check_setup.downgrade_when_smoke_passes(failed)
    assert not failed[0]["ok"], "fonts stay a failure when the smoke render fails"


def test_install_json_stdout_is_pure_json(tmp_path):
    extra = {"YAMLREEL_VENV": str(tmp_path / "venv"), "YAMLREEL_SPEC": str(tmp_path / "no-such-package-dir")}
    r = run([str(CHECK), "--install", "--json"], tmp_path, extra)
    data = json.loads(r.stdout)  # raises if progress text leaked into stdout
    assert r.returncode == 1 and data["ok"] is False, r.stdout
    assert "install failed" in r.stderr, r.stderr


@needs_sh
def test_install_guards(tmp_path):
    venv = tmp_path / "custom-venv"  # a non-default venv whose python is too old is never deleted
    (venv / "bin").mkdir(parents=True)
    (venv / "pyvenv.cfg").write_text("home = /nowhere\n", encoding="utf-8")
    py = venv / "bin" / "python"
    py.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    py.chmod(0o755)
    r = run([str(CHECK), "--install", "--json"], tmp_path, {"YAMLREEL_VENV": str(venv)})
    assert r.returncode == 1 and "not the default skill venv" in r.stderr, r.stderr
    assert (venv / "pyvenv.cfg").is_file() and py.is_file(), "custom venv must not be removed"
    json.loads(r.stdout)
    extra = {"YAMLREEL_VENV": str(tmp_path / "v2"), "YAMLREEL_SPEC": str(tmp_path / "no-such-package-dir")}
    r = run([str(CHECK), "--install", "--json"], tmp_path, extra)
    assert "YAMLREEL_SPEC is set" in r.stderr and "instead of the pinned" in r.stderr, r.stderr


@needs_sh
def test_feature_probe_and_failure_output(tmp_path):
    old = fake_yamlreel(tmp_path / "yamlreel", version="yamlreel 0.2.2", story=False, contact=False)
    ok, detail = check_setup.probe_features(str(old))
    assert not ok and "story" in detail and "--contact-frames" in detail, detail
    r = run([str(CHECK), "--json"], tmp_path, {"YAMLREEL_BIN": str(old), "YAMLREEL_VENV": str(tmp_path / "novenv"),
                                                 "PATH": path_without_yamlreel()})
    data = json.loads(r.stdout)
    assert r.returncode == 1 and not data["ok"], r.stdout
    feat = [c for c in data["checks"] if c["name"] == "features"][0]
    assert not feat["ok"] and "upgrade yamlreel" in feat["fix"], feat
    nov = fake_yamlreel(tmp_path / "novalidate", validate=False)  # validate is part of the probe
    ok, detail = check_setup.probe_features(str(nov))
    assert not ok and "validate" in detail, detail


@needs_sh
def test_version_floor_without_ceiling(tmp_path):
    assert check_setup.assess(str(fake_yamlreel(tmp_path / "a", version="yamlreel 0.3.6"))).usable is False
    assert check_setup.assess(str(fake_yamlreel(tmp_path / "b", version="yamlreel 0.3.7"))).usable is True
    four = check_setup.assess(str(fake_yamlreel(tmp_path / "c", version="yamlreel 0.4.0")))
    assert four.usable and four.feat_ok, four
    assert not check_setup.assess(str(fake_yamlreel(tmp_path / "d", version="yamlreel 0.2.2"))).usable
    assert not check_setup.assess(str(fake_yamlreel(tmp_path / "e", story=False))).usable  # right version, no features
    nover = check_setup.assess(str(fake_yamlreel(tmp_path / "f", version="no version here")))
    assert not nover.usable and not nover.runs
    missing = check_setup.assess(str(tmp_path / "does-not-exist"))
    assert not missing.usable and missing.error
    c, link = tmp_path / "c", tmp_path / "c-link"  # cached by real path
    link.symlink_to(c)
    assert check_setup.assess(str(link)) is check_setup.assess(str(c))


@needs_sh
def test_candidate_order(tmp_path, monkeypatch):
    bad_dir, path_dir, venv_dir = tmp_path / "badbin", tmp_path / "pathbin", tmp_path / "venv" / "bin"
    for d in (bad_dir, path_dir, venv_dir):
        d.mkdir(parents=True)
    bad = fake_yamlreel(bad_dir / "yamlreel", version="yamlreel 0.2.2", story=False, contact=False)
    on_path = fake_yamlreel(path_dir / "yamlreel", version="yamlreel 0.3.8")
    in_venv = fake_yamlreel(venv_dir / "yamlreel", version="yamlreel 0.3.7")
    explicit = fake_yamlreel(tmp_path / "explicit", version="yamlreel 0.3.9")
    clean = path_without_yamlreel()
    monkeypatch.setenv("YAMLREEL_VENV", str(tmp_path / "venv"))

    def setenv(bin_: Path | None, path_first: Path | None) -> None:
        if bin_ is None:
            monkeypatch.delenv("YAMLREEL_BIN", raising=False)
        else:
            monkeypatch.setenv("YAMLREEL_BIN", str(bin_))
        monkeypatch.setenv("PATH", os.pathsep.join([str(path_first), clean]) if path_first else clean)

    setenv(explicit, path_dir)  # $YAMLREEL_BIN, then PATH, then the venv
    assert check_setup.candidates() == [str(explicit), str(on_path), str(in_venv)]
    assert check_setup.find_yamlreel() == str(explicit)
    mismatch = check_setup.resolution_check(str(on_path))
    assert mismatch and not mismatch["ok"] and str(explicit) in mismatch["detail"], mismatch
    setenv(None, path_dir)  # PATH wins over a stale venv
    assert check_setup.find_yamlreel() == str(on_path)
    assert check_setup.resolution_check(str(on_path)) is None
    mismatch = check_setup.resolution_check(str(in_venv))
    assert mismatch and "would run" in mismatch["detail"], mismatch
    setenv(bad, path_dir)  # an unusable $YAMLREEL_BIN is skipped
    assert check_setup.find_yamlreel() == str(on_path)
    setenv(None, bad_dir)  # an old yamlreel on PATH falls through to the venv
    assert check_setup.find_yamlreel() == str(in_venv)
    setenv(None, None)  # the venv alone
    assert check_setup.find_yamlreel() == str(in_venv)
    monkeypatch.setenv("YAMLREEL_VENV", str(tmp_path / "novenv"))
    assert check_setup.find_yamlreel() is None
    (tmp_path / "good.yaml").write_text(GOOD_SPEC, encoding="utf-8")  # the CLI says why
    r = run([str(RENDER), "good.yaml", "--stage", "preview"], tmp_path, {"YAMLREEL_BIN": None, "PATH": str(bad_dir) + os.pathsep + clean})
    assert r.returncode == 1 and "no usable yamlreel (wrong version or missing features)" in r.stderr, r.stderr


@needs_sh
def test_skill_copy_check(tmp_path):
    same = fake_yamlreel(tmp_path / "same", skill_path=SKILL)
    assert check_setup.skill_copy_check(str(same)) == check_setup.check("skill-copy", True, "same as the skill inside yamlreel")
    copy = tmp_path / "copy" / "yamlreel-video-skills"
    shutil.copytree(SKILL, copy, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    ident = check_setup.skill_copy_check(str(fake_yamlreel(tmp_path / "ident", skill_path=copy)))
    assert ident["ok"] and not ident.get("warning"), ident
    with (copy / "references" / "voiceover.md").open("ab") as f:
        f.write(b"x")
    changed = check_setup.skill_copy_check(str(fake_yamlreel(tmp_path / "changed", version="yamlreel 0.3.7", skill_path=copy)))
    assert changed["ok"] and changed["warning"], changed
    assert "differs from the one in yamlreel 0.3.7" in changed["detail"] and str(copy) in changed["detail"]
    in_git = any((d / ".git").exists() for d in (SKILL, *SKILL.parents))  # this checkout may be a git work tree
    assert changed["fix"] == ("this copy is inside a git checkout: update it with git" if in_git
                              else f"yamlreel skill install --force --dest {SKILL.parent}")
    skipped = check_setup.skill_copy_check(str(fake_yamlreel(tmp_path / "noskill")))
    assert skipped["ok"] and skipped["detail"] == "skipped (this yamlreel has no skill command)", skipped


def test_scripts_leave_no_bytecode_in_the_source_tree():
    assert not list(SKILL.rglob("__pycache__")), "importing or running the bundled scripts wrote a cache"
    assert stat.S_ISREG(RENDER.stat().st_mode)


def test_upgrade_message_names_github_below_the_floor():
    assert "git+https://github.com/nsijwali/yamlreel" in check_setup.upgrade_msg("yamlreel 0.3.6")
    assert "git+https" in check_setup.upgrade_msg("")
    assert "git+https" not in check_setup.upgrade_msg("yamlreel 0.3.7")


@needs_sh
def test_skill_copy_inside_git_checkout_says_update_with_git(tmp_path):
    repo = tmp_path / "repo"
    copy = repo / "skills" / "yamlreel-video-skills"
    shutil.copytree(SKILL, copy, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (repo / ".git").mkdir()
    (copy / "references" / "voiceover.md").write_text("edited\n", encoding="utf-8")
    # run the copy's own check_setup against a fake yamlreel whose bundled skill is the pristine one
    code = ("import sys; sys.dont_write_bytecode = True; sys.path.insert(0, %r); import check_setup, json; "
            "print(json.dumps(check_setup.skill_copy_check(sys.argv[1])))" % str(copy / "scripts"))
    fake = fake_yamlreel(tmp_path / "fake", skill_path=SKILL)
    out = subprocess.run([sys.executable, "-c", code, str(fake)], capture_output=True, text=True,
                         env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    res = json.loads(out.stdout)
    assert res["warning"] and "update it with git" in res["fix"] and "--force" not in res["fix"], res
