#!/usr/bin/env python3
"""BotDelus — Full Automated Git Sync & Zero-Conflict VPS Deployment.

Usage:
  1. Put your Git repository URL into `GIT_REPO_URL` below (or in `.deploy.env`).
  2. Run `python fuull_deploy.py` whenever you update the project.

Options:
  python fuull_deploy.py --check-only   # Validate Git safety, .gitignore & local .env without changing server
  python fuull_deploy.py --skip-git     # Deploy current remote branch to server without committing/pushing locally
  python fuull_deploy.py --sync-env     # Update non-secret settings/AI/Wallet keys in server Back-End/.env
  python fuull_deploy.py --logs         # Show live remote container logs
"""
from __future__ import annotations

import argparse
import getpass
import importlib
import os
import secrets
import shlex
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

# ==============================================================================
#  DEPLOYMENT CONFIGURATION
# ==============================================================================
GIT_REPO_URL = "https://github.com/Kabir0067/BotDelus.git"
DEFAULT_BRANCH = "main"
DEFAULT_DB_MODE = "sqlite"  # "sqlite" (fast zero-overhead default) | "postgres"

SERVER_HOST = "185.184.71.29"
SERVER_PORT = 22
SERVER_USER = "delus"
DOMAIN = "bot.delus.tech"
REMOTE_APP_DIR = "apps/botdelus"  # Isolated folder inside /home/<user>/apps/botdelus
COMPOSE_PROJECT = "botdelus"

PREFERRED_WEB_PORT = 18080  # Loopback port behind host Nginx (never steals port 80 from other apps)
PREFERRED_API_PORT = 18000  # Loopback port for API container (never steals port 8000 from other apps)
# ==============================================================================

ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "Back-End"
FRONTEND_DIR = ROOT / "Front-End"
LOCAL_BACKEND_ENV = BACKEND_DIR / ".env"
LOCAL_DEPLOY_ENV = ROOT / ".deploy.env"
ROOT_GITIGNORE = ROOT / ".gitignore"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def step(idx: int, total: int, title: str) -> None:
    print(f"\n\033[96m[{idx}/{total}] {title}\033[0m")


def ok(msg: str) -> None:
    print(f"  \033[92m✓\033[0m {msg}")


def warn(msg: str) -> None:
    print(f"  \033[93m!\033[0m {msg}")


def fail(msg: str, code: int = 1) -> None:
    print(f"\n\033[91m✗ ERROR:\033[0m {msg}", file=sys.stderr)
    sys.exit(code)


def parse_env_file(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    return parse_env_text(path.read_text(encoding="utf-8", errors="replace"))


def parse_env_text(text: str) -> dict[str, str]:
    data: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        # Strip inline comment only when unquoted and preceded by space+#
        if val and val[0] not in ('"', "'") and " #" in val:
            val = val.split(" #", 1)[0].rstrip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
            val = val[1:-1]
        data[key] = val
    return data


def format_env_text(data: dict[str, str]) -> str:
    lines = [
        "# Generated and maintained by fuull_deploy.py for BotDelus production",
        f"# Updated at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]
    for k, v in data.items():
        val = str(v)
        if any(ch in val for ch in (" ", "#", "\t", "$")) and not (val.startswith('"') and val.endswith('"')):
            val = '"' + val.replace('"', '\\"') + '"'
        lines.append(f"{k}={val}")
    return "\n".join(lines) + "\n"


def run_local(cmd: list[str], *, check: bool = True, capture: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        cwd=str(ROOT),
        text=True,
        encoding="utf-8",
        errors="replace",
        check=check,
        capture_output=capture,
    )


def ensure_paramiko():
    try:
        return importlib.import_module("paramiko")
    except ImportError:
        for sp in (
            BACKEND_DIR / ".venv" / "Lib" / "site-packages",
            *sorted((BACKEND_DIR / ".venv" / "lib").glob("python*/site-packages")),
        ):
            if sp.exists() and str(sp) not in sys.path:
                sys.path.append(str(sp))
        try:
            return importlib.import_module("paramiko")
        except ImportError:
            warn("Installing 'paramiko' (SSH library)...")
            py_candidates = [sys.executable, str(BACKEND_DIR / ".venv" / "Scripts" / "python.exe"), str(BACKEND_DIR / ".venv" / "bin" / "python")]
            for py_bin in py_candidates:
                if Path(py_bin).exists() and subprocess.run([py_bin, "-m", "pip", "install", "--quiet", "paramiko"], check=False).returncode == 0:
                    for sp in (BACKEND_DIR / ".venv" / "Lib" / "site-packages", *sorted((BACKEND_DIR / ".venv" / "lib").glob("python*/site-packages"))):
                        if sp.exists() and str(sp) not in sys.path:
                            sys.path.append(str(sp))
                    return importlib.import_module("paramiko")
            fail("Could not install paramiko automatically. Run `pip install paramiko` in Back-End/.venv and retry.")


def resolve_config(args: argparse.Namespace) -> dict[str, str]:
    d_env = parse_env_file(LOCAL_DEPLOY_ENV)
    b_env = parse_env_file(LOCAL_BACKEND_ENV)

    git_url = (args.git_url or GIT_REPO_URL or d_env.get("GIT_REPO_URL", "") or os.getenv("GIT_REPO_URL", "")).strip()
    if not git_url and (ROOT / ".git").exists():
        res = run_local(["git", "remote", "get-url", "origin"], check=False, capture=True)
        if res.returncode == 0:
            git_url = res.stdout.strip()

    password = (
        os.getenv("BOTDELUS_SSH_PASSWORD")
        or os.getenv("DEPLOY_PASSWORD")
        or d_env.get("DEPLOY_PASSWORD", "")
    ).strip()
    ssh_key = (os.getenv("DEPLOY_SSH_KEY") or d_env.get("DEPLOY_SSH_KEY", "")).strip()

    return {
        "git_url": git_url,
        "branch": (args.branch or d_env.get("GIT_BRANCH", "") or DEFAULT_BRANCH).strip(),
        "db_mode": (args.db or d_env.get("DEPLOY_DB", "") or DEFAULT_DB_MODE).strip().lower(),
        "host": (d_env.get("DEPLOY_HOST") or SERVER_HOST).strip(),
        "port": str(int(d_env.get("DEPLOY_PORT") or SERVER_PORT)),
        "user": (d_env.get("DEPLOY_USER") or SERVER_USER).strip(),
        "password": password,
        "ssh_key": ssh_key,
        "domain": (d_env.get("DEPLOY_DOMAIN") or DOMAIN).strip(),
        "app_dir": (d_env.get("DEPLOY_APP_DIR") or REMOTE_APP_DIR).strip().strip("/"),
        "support_email": (d_env.get("SUPPORT_EMAIL") or b_env.get("EMAIL_FROM_ADDRESS") or f"admin@{DOMAIN}").strip(),
    }


def preflight_check(cfg: dict[str, str], skip_git: bool) -> None:
    if not ROOT_GITIGNORE.exists():
        fail(".gitignore not found at repository root — refusing to risk committing secrets.")
    gi_text = ROOT_GITIGNORE.read_text(encoding="utf-8", errors="replace")
    for pattern in (".env", ".deploy.env", "node_modules", ".venv"):
        if pattern not in gi_text:
            fail(f"Root .gitignore must ignore '{pattern}' before running Git deploy.")

    if not LOCAL_BACKEND_ENV.exists():
        fail("Back-End/.env not found. Create/configure Back-End/.env first.")

    git_check = run_local(["git", "--version"], check=False, capture=True)
    if git_check.returncode != 0 and not skip_git:
        fail("Git CLI is not installed locally. Install Git and retry.")

    if (ROOT / ".git").exists():
        tracked = run_local(["git", "ls-files", "Back-End/.env", ".deploy.env"], check=False, capture=True)
        if tracked.stdout.strip():
            fail(f"Secret file is tracked in Git: {tracked.stdout.strip()}. Untrack it with `git rm --cached`.")

    ok("Local .gitignore & secret safety checks passed")
    if not skip_git and not cfg["git_url"]:
        print(
            "\n\033[93m[INFO] GIT_REPO_URL ҳоло холӣ аст!\033[0m\n"
            f"  1) Дар файли `{Path(__file__).name}` сатри `GIT_REPO_URL = \"https://...\"` ё дар `.deploy.env` ворид кунед.\n"
            "  2) Баъд аз гузоштани линк дубора `python fuull_deploy.py` (ё бо `--skip-git` барои санҷиш) иҷро намоед.\n"
        )
        fail("GIT_REPO_URL is empty.", code=2)


def sync_git_repo(cfg: dict[str, str], commit_msg: str) -> None:
    git_dir = ROOT / ".git"
    branch = cfg["branch"]
    git_url = cfg["git_url"]

    if not git_dir.exists():
        ok(f"Initializing Git repository on branch '{branch}'...")
        run_local(["git", "init", "-b", branch])

    name_res = run_local(["git", "config", "--get", "user.name"], check=False, capture=True)
    email_res = run_local(["git", "config", "--get", "user.email"], check=False, capture=True)
    if not name_res.stdout.strip():
        run_local(["git", "config", "user.name", "BotDelus Deploy"])
    if not email_res.stdout.strip():
        run_local(["git", "config", "user.email", cfg["support_email"]])

    run_local(["git", "branch", "-M", branch])

    remote_res = run_local(["git", "remote", "get-url", "origin"], check=False, capture=True)
    if remote_res.returncode != 0:
        run_local(["git", "remote", "add", "origin", git_url])
        ok(f"Added remote origin -> {git_url}")
    elif remote_res.stdout.strip() != git_url:
        run_local(["git", "remote", "set-url", "origin", git_url])
        ok(f"Updated remote origin -> {git_url}")

    run_local(["git", "add", "-A"])
    staged = run_local(["git", "diff", "--cached", "--name-only"], capture=True).stdout.splitlines()
    forbidden = [
        p for p in staged
        if (Path(p).name in (".env", ".deploy.env") or (Path(p).name.startswith(".env.") and not p.endswith(".example")) or "db.sqlite3" in p)
    ]
    if forbidden:
        run_local(["git", "reset", "HEAD", "--", *forbidden])
        fail(f"Blocked forbidden files from being committed: {forbidden}")

    if staged:
        ok(f"Committing {len(staged)} changed file(s)...")
        run_local(["git", "commit", "-m", commit_msg])
    else:
        ok("Working tree already clean — no new local commit needed.")

    ok(f"Pushing branch '{branch}' to origin...")
    push = run_local(["git", "push", "-u", "origin", branch], check=False, capture=True)
    if push.returncode != 0:
        warn(push.stderr.strip() or push.stdout.strip())
        warn("Remote has newer history — attempting `git pull --rebase` and push...")
        rebase = run_local(["git", "pull", "--rebase", "origin", branch], check=False, capture=True)
        if rebase.returncode != 0:
            fail(f"Could not rebase automatically:\n{rebase.stderr}\nResolve manually or inspect remote.")
        run_local(["git", "push", "-u", "origin", branch])
    ok(f"Git sync complete ({branch})")


class RemoteClient:
    def __init__(self, paramiko_mod, host: str, port: int, user: str, password: str, ssh_key: str):
        self.paramiko = paramiko_mod
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.ssh_key = ssh_key
        self.client = paramiko_mod.SSHClient()
        self.client.set_missing_host_key_policy(paramiko_mod.AutoAddPolicy())

    def connect(self) -> None:
        kwargs: dict = {
            "hostname": self.host,
            "port": self.port,
            "username": self.user,
            "timeout": 20,
            "look_for_keys": True,
            "allow_agent": True,
        }
        if self.ssh_key and Path(self.ssh_key).exists():
            kwargs["key_filename"] = self.ssh_key
        if self.password:
            kwargs["password"] = self.password
        try:
            self.client.connect(**kwargs)
            transport = self.client.get_transport()
            if transport is not None:
                transport.set_keepalive(10)
        except Exception as exc:
            fail(f"SSH connection to {self.user}@{self.host}:{self.port} failed: {exc}")

    def ensure_connected(self) -> None:
        transport = self.client.get_transport()
        if transport is not None and transport.is_active():
            return
        try:
            self.client.close()
        except Exception:
            pass
        self.client = self.paramiko.SSHClient()
        self.client.set_missing_host_key_policy(self.paramiko.AutoAddPolicy())
        self.connect()

    def close(self) -> None:
        try:
            self.client.close()
        except Exception:
            pass

    def run_resilient(self, cmd: str, *, use_sudo: bool = False, stream: bool = True, check: bool = True) -> tuple[int, str]:
        """Run long-lived commands (Docker build, git fetch) detached on server and tail logs across SSH drops."""
        tag = f"botdelus_{int(time.time())}_{os.getpid()}"
        script_path = f"/tmp/{tag}.sh"
        log_path = f"/tmp/{tag}.log"
        rc_path = f"/tmp/{tag}.rc"
        pid_path = f"/tmp/{tag}.pid"
        wrapper = (
            "#!/usr/bin/env bash\n"
            "set +e\n"
            f"(\n{cmd}\n) > {shlex.quote(log_path)} 2>&1\n"
            "rc=$?\n"
            f"echo \"$rc\" > {shlex.quote(rc_path)}\n"
        )
        self.put_text(script_path, wrapper, mode=0o700)
        launch = (
            f"rm -f {shlex.quote(log_path)} {shlex.quote(rc_path)} {shlex.quote(pid_path)} && "
            f"nohup bash {shlex.quote(script_path)} >/dev/null 2>&1 </dev/null & "
            f"echo $! > {shlex.quote(pid_path)}"
        )
        if use_sudo:
            self.sudo(launch, check=True, stream=False)
        else:
            self.run(launch, check=True, stream=False)

        offset = 0
        collected: list[str] = []
        final_rc: int | None = None
        while True:
            time.sleep(3)
            try:
                self.ensure_connected()
                sftp = self.client.open_sftp()
                try:
                    try:
                        st = sftp.stat(log_path)
                        size = st.st_size or 0
                        if size > offset:
                            with sftp.open(log_path, "rb") as fp:
                                fp.seek(offset)
                                chunk = fp.read(size - offset)
                            offset = size
                            text = chunk.decode("utf-8", errors="replace")
                            collected.append(text)
                            if stream:
                                for ln in text.splitlines():
                                    if ln.strip():
                                        sys.stdout.write("    " + ln + "\n")
                                sys.stdout.flush()
                    except FileNotFoundError:
                        pass
                    try:
                        with sftp.open(rc_path, "r") as fp:
                            raw_rc = fp.read()
                            rc_str = (raw_rc.decode("utf-8", errors="replace") if isinstance(raw_rc, bytes) else str(raw_rc)).strip()
                            if rc_str.lstrip("-").isdigit():
                                final_rc = int(rc_str)
                                try:
                                    st2 = sftp.stat(log_path)
                                    if (st2.st_size or 0) > offset:
                                        with sftp.open(log_path, "rb") as fp2:
                                            fp2.seek(offset)
                                            tail = fp2.read((st2.st_size or 0) - offset).decode("utf-8", errors="replace")
                                        collected.append(tail)
                                        if stream:
                                            for ln in tail.splitlines():
                                                if ln.strip():
                                                    sys.stdout.write("    " + ln + "\n")
                                            sys.stdout.flush()
                                except FileNotFoundError:
                                    pass
                                break
                    except FileNotFoundError:
                        pass
                finally:
                    sftp.close()
            except (OSError, EOFError, self.paramiko.SSHException) as exc:
                warn(f"SSH stream interrupted ({exc}) — job continues safely on server, reconnecting...")
                try:
                    self.client.close()
                except Exception:
                    pass
                time.sleep(2)

        cleanup = f"rm -f {shlex.quote(script_path)} {shlex.quote(log_path)} {shlex.quote(rc_path)} {shlex.quote(pid_path)}"
        if use_sudo:
            self.sudo(cleanup, check=False)
        else:
            self.run(cleanup, check=False)

        full_out = "".join(collected)
        if check and (final_rc is None or final_rc != 0):
            fail(f"Remote command failed (exit {final_rc}): {cmd}\n{full_out[-2500:]}")
        return (final_rc if final_rc is not None else -1), full_out

    def run(self, cmd: str, *, check: bool = True, stream: bool = False, stdin_text: str | None = None, retries: int = 3) -> tuple[int, str, str]:
        last_exc: Exception | None = None
        for attempt in range(retries):
            try:
                return self._run_once(cmd, check=check, stream=stream, stdin_text=stdin_text)
            except (OSError, EOFError, self.paramiko.SSHException) as exc:
                last_exc = exc
                if attempt < retries - 1:
                    warn(f"SSH transient disconnect ({exc}); reconnecting ({attempt + 1}/{retries - 1})...")
                    try:
                        self.client.close()
                    except Exception:
                        pass
                    time.sleep(2)
                    continue
                break
        if check:
            fail(f"Remote command aborted after {retries} SSH attempts: {cmd}\n{last_exc}")
        return -1, "", str(last_exc or "")

    def _run_once(self, cmd: str, *, check: bool = True, stream: bool = False, stdin_text: str | None = None) -> tuple[int, str, str]:
        self.ensure_connected()
        stdin, stdout, stderr = self.client.exec_command(f"bash -lc {shlex.quote(cmd)}", get_pty=False, timeout=300)
        if stream:
            stdout.channel.set_combine_stderr(True)
        if stdin_text is not None:
            stdin.write(stdin_text)
            stdin.flush()
        stdin.channel.shutdown_write()
        out_chunks: list[str] = []
        if stream:
            for line in iter(stdout.readline, ""):
                sys.stdout.write("    " + line)
                sys.stdout.flush()
                out_chunks.append(line)
            err = ""
        else:
            out_chunks.append(stdout.read().decode("utf-8", errors="replace"))
            err = stderr.read().decode("utf-8", errors="replace")
        rc = stdout.channel.recv_exit_status()
        out = "".join(out_chunks)
        if check and rc != 0:
            fail(f"Remote command failed (exit {rc}): {cmd}\n{err.strip() or out.strip()}")
        return rc, out, err

    def sudo(self, cmd: str, *, check: bool = True, stream: bool = False) -> tuple[int, str, str]:
        qcmd = shlex.quote(cmd)
        wrapped = f"if [ \"$(id -u)\" -eq 0 ]; then bash -lc {qcmd}; else sudo -S -p '' bash -lc {qcmd}; fi"
        stdin_payload = f"{self.password}\n" if self.password else ""
        return self.run(wrapped, check=check, stream=stream, stdin_text=stdin_payload)

    def get_text(self, remote_path: str) -> str | None:
        self.ensure_connected()
        sftp = self.client.open_sftp()
        try:
            with sftp.open(remote_path, "r") as fp:
                raw = fp.read()
                return raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else str(raw)
        except FileNotFoundError:
            return None
        finally:
            sftp.close()

    def put_text(self, remote_path: str, content: str, mode: int = 0o600) -> None:
        self.ensure_connected()
        sftp = self.client.open_sftp()
        try:
            parent = os.path.dirname(remote_path)
            if parent:
                self.run(f"mkdir -p {shlex.quote(parent)}")
            tmp_path = f"{remote_path}.tmp.{os.getpid()}"
            with sftp.open(tmp_path, "w") as fp:
                fp.write(content)
            sftp.chmod(tmp_path, mode)
            sftp.posix_rename(tmp_path, remote_path)
        finally:
            sftp.close()


def find_free_port(ssh: RemoteClient, start_port: int, exclude: set[int] | None = None) -> int:
    excluded = exclude or set()
    _, out, _ = ssh.run("ss -ltnH | awk '{print $4}' | awk -F: '{print $NF}' | sort -nu", check=False)
    used = {int(x) for x in out.split() if x.isdigit()} | excluded
    port = start_port
    while port in used and port < 65000:
        port += 1
    return port


def ensure_server_dependencies(ssh: RemoteClient, user: str) -> None:
    rc, distro, _ = ssh.run("cat /etc/os-release 2>/dev/null | grep -E '^(ID|VERSION_CODENAME)=' || true")
    ok(f"Connected server info: {' | '.join(distro.splitlines())}")

    # Install base OS tools if missing
    _, missing, _ = ssh.run(
        "for b in git curl nginx certbot; do command -v $b >/dev/null || echo $b; done; "
        "python3 -c 'import certbot_nginx' 2>/dev/null || echo python3-certbot-nginx"
    )
    to_install = [p for p in missing.split() if p]
    if to_install:
        ok(f"Installing missing host packages cleanly: {', '.join(to_install)}")
        ssh.sudo("DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=180 update -qq", stream=False)
        ssh.sudo(f"DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=180 install -y -qq {' '.join(to_install)}", stream=True)
    else:
        ok("git, curl, nginx & certbot are already installed")

    # Install Docker Engine + Compose v2 plugin only if missing
    has_docker, _, _ = ssh.run("command -v docker >/dev/null && docker compose version >/dev/null", check=False)
    if has_docker != 0:
        ok("Installing Docker Engine & Docker Compose v2...")
        ssh.sudo(
            "DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=180 update -qq && "
            "DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=180 install -y -qq ca-certificates curl gnupg lsb-release && "
            "curl -fsSL https://get.docker.com | sh && "
            "systemctl enable --now docker",
            stream=True,
        )
    else:
        ok("Docker & Docker Compose v2 already available")

    ssh.sudo(f"usermod -aG docker {shlex.quote(user)} || true", check=False)


def build_production_env(local_env: dict[str, str], remote_env: dict[str, str], cfg: dict[str, str], web_port: int, api_port: int, sync_env: bool) -> str:
    domain = cfg["domain"]
    base = dict(local_env)
    if remote_env and not sync_env:
        # Preserve already deployed server settings unless --sync-env requested
        merged = {**base, **remote_env}
    else:
        merged = dict(base)
        # Always preserve stateful encryption/database secrets on server
        for sticky in ("SECRET_KEY", "FIELD_ENCRYPTION_KEY", "POSTGRES_PASSWORD", "POSTGRES_USER", "POSTGRES_DB"):
            if remote_env.get(sticky) and remote_env[sticky] != "change-me":
                merged[sticky] = remote_env[sticky]

    def valid_secret(val: str | None) -> bool:
        return bool(val and "change-me" not in val and "dev-insecure" not in val)

    if not valid_secret(merged.get("SECRET_KEY")):
        merged["SECRET_KEY"] = secrets.token_urlsafe(64)
    if not valid_secret(merged.get("POSTGRES_PASSWORD")):
        merged["POSTGRES_PASSWORD"] = secrets.token_urlsafe(24)
    if not valid_secret(merged.get("FIELD_ENCRYPTION_KEY")):
        # Try reading local fernet or generate a fresh URL-safe 32-byte key base64
        import base64
        merged["FIELD_ENCRYPTION_KEY"] = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()

    merged.setdefault("POSTGRES_DB", "botdelus")
    merged.setdefault("POSTGRES_USER", "botdelus")
    merged["ENVIRONMENT"] = "production"
    merged["DEBUG"] = "false"
    merged["ALLOWED_HOSTS"] = f"{domain},127.0.0.1,localhost,web"
    merged["BACKEND_URL"] = f"https://{domain}"
    merged["FRONTEND_URL"] = f"https://{domain}"
    if cfg.get("db_mode") == "postgres":
        merged["DB_ENGINE"] = "postgres"
        merged["POSTGRES_HOST"] = "db"
        merged["POSTGRES_PORT"] = "5432"
    else:
        merged["DB_ENGINE"] = "sqlite"
        merged["SQLITE_PATH"] = "/app/data/db.sqlite3"
    merged["REDIS_URL"] = "redis://redis:6379/0"
    merged["CORS_ALLOWED_ORIGINS"] = f"https://{domain}"
    merged["CSRF_TRUSTED_ORIGINS"] = f"https://{domain}"
    merged["GOOGLE_REDIRECT_URI"] = f"https://{domain}/auth/google/callback"
    merged["OPENROUTER_SITE_URL"] = f"https://{domain}"
    merged["TELEGRAM_WEBHOOK_BASE_URL"] = f"https://{domain}"
    merged["BOTDELUS_WEB_BIND"] = f"127.0.0.1:{web_port}"
    merged["BOTDELUS_API_BIND"] = f"127.0.0.1:{api_port}"
    if not str(merged.get("SENTRY_DSN", "")).lower().startswith(("http://", "https://")):
        merged["SENTRY_DSN"] = ""
    merged.setdefault("AI_MAX_ATTEMPTS", "40")
    merged.setdefault("AI_REQUEST_TIMEOUT", "25")
    merged.setdefault("SUPPORT_EMAIL", cfg["support_email"])
    return format_env_text(merged)


def configure_nginx_and_ssl(ssh: RemoteClient, cfg: dict[str, str], web_port: int) -> bool:
    domain = cfg["domain"]
    avail = f"/etc/nginx/sites-available/{domain}.conf"
    enabled = f"/etc/nginx/sites-enabled/{domain}.conf"
    ssl_cert = f"/etc/letsencrypt/live/{domain}/fullchain.pem"

    # Keep SSL server block if certificate already issued, otherwise write clean HTTP block first
    has_cert_rc, _, _ = ssh.sudo(f"test -f {shlex.quote(ssl_cert)}", check=False)
    nginx_conf = (
        f"# Managed by BotDelus fuull_deploy.py — isolated virtual host for {domain}\n"
        f"# Supports direct DNS, Cloudflare Flexible, Full & Full (Strict)\n"
        "map $http_cf_visitor $botdelus_cf_https { default 0; ~*\"https\" 1; }\n"
        "map $botdelus_cf_https $botdelus_proto { 1 https; default $scheme; }\n\n"
        "server {\n"
        "    listen 80;\n"
        "    listen [::]:80;\n"
        f"    server_name {domain};\n"
        "    client_max_body_size 25m;\n\n"
        "    location /.well-known/acme-challenge/ {\n"
        "        root /var/www/html;\n"
        "    }\n\n"
        "    location / {\n"
        f"        proxy_pass http://127.0.0.1:{web_port};\n"
        "        proxy_http_version 1.1;\n"
        "        proxy_set_header Host $host;\n"
        "        proxy_set_header X-Real-IP $remote_addr;\n"
        "        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;\n"
        "        proxy_set_header X-Forwarded-Proto $botdelus_proto;\n"
        "        proxy_set_header Connection \"\";\n"
        "        proxy_buffering off;\n"
        "        proxy_read_timeout 300s;\n"
        "    }\n"
        "}\n"
    )
    if has_cert_rc == 0:
        existing_conf = ssh.get_text(avail) or ""
        if f"proxy_pass http://127.0.0.1:{web_port};" in existing_conf and "443" in existing_conf:
            ok(f"Existing HTTPS Nginx virtual host for {domain} already targets port {web_port}")
            ssh.sudo("nginx -t && systemctl reload nginx")
            return True

    remote_tmp = f"/tmp/nginx-{domain}.conf"
    ssh.put_text(remote_tmp, nginx_conf, mode=0o644)
    ssh.sudo("mkdir -p /var/www/html /etc/nginx/sites-available /etc/nginx/sites-enabled")
    ssh.sudo(
        f"if [ -f {shlex.quote(avail)} ]; then cp {shlex.quote(avail)} {shlex.quote(avail)}.bak; fi && "
        f"mv {shlex.quote(remote_tmp)} {shlex.quote(avail)} && "
        f"ln -sfn {shlex.quote(avail)} {shlex.quote(enabled)} && "
        f"if nginx -t; then systemctl enable --now nginx && systemctl reload nginx; "
        f"else rm -f {shlex.quote(enabled)} && ([ -f {shlex.quote(avail)}.bak ] && mv {shlex.quote(avail)}.bak {shlex.quote(avail)} || true); exit 1; fi"
    )
    ok(f"Nginx virtual host configured for {domain} -> 127.0.0.1:{web_port}")

    try:
        resolved = socket.gethostbyname(domain)
    except OSError:
        resolved = ""
    if not resolved:
        warn(f"DNS for {domain} is unresolved right now. Skipping Certbot SSL until DNS A-record is set.")
        return False

    via_cf = resolved != cfg["host"]
    ok(f"DNS resolved ({domain} -> {resolved}{' via Cloudflare Proxy' if via_cf else ''}). Issuing Let's Encrypt SSL...")
    rc, _, err = ssh.sudo(
        f"certbot --nginx -d {shlex.quote(domain)} --non-interactive --agree-tos --no-redirect "
        f"-m {shlex.quote(cfg['support_email'])}",
        check=False,
        stream=True,
    )
    if rc == 0:
        ok(f"HTTPS Let's Encrypt certificate active for https://{domain}")
        return True

    # Fallback: Origin TLS certificate so Cloudflare 'Full' SSL mode works even if HTTP-01 challenge was intercepted
    warn(f"Certbot returned code {rc} — provisioning fallback TLS origin certificate on port 443 for Cloudflare Full mode...")
    origin_dir = "/etc/ssl/botdelus"
    origin_crt = f"{origin_dir}/{domain}.crt"
    origin_key = f"{origin_dir}/{domain}.key"
    ssh.sudo(
        f"mkdir -p {origin_dir} && openssl req -x509 -nodes -newkey rsa:2048 -days 3650 "
        f"-keyout {shlex.quote(origin_key)} -out {shlex.quote(origin_crt)} -subj '/CN={domain}'"
    )
    nginx_with_tls = (
        nginx_conf
        + "\nserver {\n"
        + "    listen 443 ssl http2;\n"
        + "    listen [::]:443 ssl http2;\n"
        + f"    server_name {domain};\n"
        + "    client_max_body_size 25m;\n"
        + f"    ssl_certificate     {origin_crt};\n"
        + f"    ssl_certificate_key {origin_key};\n"
        + "    ssl_protocols TLSv1.2 TLSv1.3;\n\n"
        + "    location / {\n"
        + f"        proxy_pass http://127.0.0.1:{web_port};\n"
        + "        proxy_http_version 1.1;\n"
        + "        proxy_set_header Host $host;\n"
        + "        proxy_set_header X-Real-IP $remote_addr;\n"
        + "        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;\n"
        + "        proxy_set_header X-Forwarded-Proto https;\n"
        + "        proxy_set_header Connection \"\";\n"
        + "        proxy_buffering off;\n"
        + "        proxy_read_timeout 300s;\n"
        + "    }\n"
        + "}\n"
    )
    ssh.put_text(remote_tmp, nginx_with_tls, mode=0o644)
    ssh.sudo(f"mv {shlex.quote(remote_tmp)} {shlex.quote(avail)} && nginx -t && systemctl reload nginx")
    ok(f"HTTPS Origin TLS enabled for {domain} (compatible with Cloudflare Flexible & Full)")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="BotDelus automated Git + VPS full deploy")
    parser.add_argument("--git-url", default="", help="Override Git repository URL")
    parser.add_argument("--branch", default="", help="Git branch (default: main)")
    parser.add_argument("--db", choices=["sqlite", "postgres"], default="", help="Server DB engine (default: sqlite)")
    parser.add_argument("-m", "--message", default="", help="Git commit message")
    parser.add_argument("--skip-git", action="store_true", help="Skip local git commit & push")
    parser.add_argument("--sync-env", action="store_true", help="Sync AI/Wallet/Email keys from local Back-End/.env to server")
    parser.add_argument("--check-only", "--dry-run", action="store_true", help="Verify local setup & SSH connectivity without changing server")
    parser.add_argument("--logs", action="store_true", help="Show remote Docker Compose logs and exit")
    args = parser.parse_args()

    cfg = resolve_config(args)

    if not cfg["password"] and not cfg["ssh_key"] and not args.check_only:
        cfg["password"] = getpass.getpass(f"SSH password for {cfg['user']}@{cfg['host']}: ")

    total_steps = 7
    step(1, total_steps, "Pre-flight & Security Audit")
    preflight_check(cfg, skip_git=args.skip_git)

    if args.check_only:
        ok(f"Target server: {cfg['user']}@{cfg['host']}:{cfg['port']} | Domain: https://{cfg['domain']} | DB: {cfg['db_mode']} | Branch: {cfg['branch']}")
        ok("Dry-run check complete. Ready to deploy!")
        return

    paramiko_mod = ensure_paramiko()

    if not args.skip_git and not args.logs:
        step(2, total_steps, "Local Git Commit & Push")
        msg = args.message.strip() or f"Deploy BotDelus ({datetime.now().strftime('%Y-%m-%d %H:%M')})"
        sync_git_repo(cfg, msg)
    else:
        step(2, total_steps, "Local Git Sync (skipped)")

    step(3, total_steps, f"Connecting via SSH ({cfg['user']}@{cfg['host']}:{cfg['port']})")
    ssh = RemoteClient(paramiko_mod, cfg["host"], int(cfg["port"]), cfg["user"], cfg["password"], cfg["ssh_key"])
    ssh.connect()
    try:
        _, home_out, _ = ssh.run("echo $HOME")
        remote_home = home_out.strip()
        remote_repo = f"{remote_home}/{cfg['app_dir']}"

        compose_file = "Back-End/docker-compose.yml" if cfg["db_mode"] == "postgres" else "Back-End/docker-compose.sqlite.yml"
        if args.logs:
            ssh.run(f"cd {shlex.quote(remote_repo)} && docker compose -p {COMPOSE_PROJECT} -f {compose_file} logs --tail=80", stream=True)
            return

        step(4, total_steps, "Checking & Installing Server Dependencies (Isolated)")
        ensure_server_dependencies(ssh, cfg["user"])

        step(5, total_steps, f"Syncing Code from Git & Provisioning Production .env ({remote_repo})")
        has_repo, _, _ = ssh.run(f"test -d {shlex.quote(remote_repo)}/.git", check=False)
        if has_repo != 0:
            ok(f"Cloning {cfg['git_url']} -> {remote_repo}")
            ssh.run(f"mkdir -p {shlex.quote(os.path.dirname(remote_repo))}")
            ssh.run_resilient(
                f"git -c http.version=HTTP/1.1 clone -b {shlex.quote(cfg['branch'])} {shlex.quote(cfg['git_url'])} {shlex.quote(remote_repo)}",
                stream=True,
            )
        else:
            ok(f"Updating existing checkout in {remote_repo}")
            ssh.run_resilient(
                f"cd {shlex.quote(remote_repo)} && "
                f"git remote set-url origin {shlex.quote(cfg['git_url'])} && "
                f"git -c http.version=HTTP/1.1 fetch origin {shlex.quote(cfg['branch'])} && "
                f"git checkout -B {shlex.quote(cfg['branch'])} origin/{shlex.quote(cfg['branch'])}",
                stream=True,
            )

        remote_env_path = f"{remote_repo}/Back-End/.env"
        existing_remote_env = parse_env_text(ssh.get_text(remote_env_path) or "")
        local_backend_env = parse_env_file(LOCAL_BACKEND_ENV)

        # Keep existing bound ports if BotDelus already assigned loopback ports; otherwise pick free ones cleanly
        prev_web_bind = existing_remote_env.get("BOTDELUS_WEB_BIND", "")
        prev_api_bind = existing_remote_env.get("BOTDELUS_API_BIND", "")
        web_port = int(prev_web_bind.split(":")[-1]) if ":" in prev_web_bind and prev_web_bind.split(":")[-1].isdigit() else find_free_port(ssh, PREFERRED_WEB_PORT)
        api_port = int(prev_api_bind.split(":")[-1]) if ":" in prev_api_bind and prev_api_bind.split(":")[-1].isdigit() else find_free_port(ssh, PREFERRED_API_PORT, exclude={web_port})

        prod_env_text = build_production_env(local_backend_env, existing_remote_env, cfg, web_port, api_port, args.sync_env)
        ssh.put_text(remote_env_path, prod_env_text, mode=0o640)
        # Container runs as uid 1000 (botdelus); deploy user stays in the group so it can still read the file.
        ssh.sudo(f"chown 1000:$(id -g {shlex.quote(cfg['user'])}) {shlex.quote(remote_env_path)} && chmod 640 {shlex.quote(remote_env_path)}")
        ok(f"Production Back-End/.env configured (loopback web={web_port}, api={api_port})")

        step(6, total_steps, f"Building & Starting BotDelus Stack ({cfg['db_mode'].upper()} + Redis + Celery + Gunicorn + React)")
        compose_cmd = f"cd {shlex.quote(remote_repo)} && COMPOSE_PARALLEL_LIMIT=1 docker compose -p {COMPOSE_PROJECT} -f {compose_file} --env-file Back-End/.env"
        # Use sudo if user's current non-interactive SSH session doesn't have docker group loaded yet
        use_sudo = ssh.run("docker info >/dev/null 2>&1", check=False)[0] != 0
        docker_runner = ssh.run if not use_sudo else ssh.sudo
        ok("Building backend image (single shared build for web/worker/beat)...")
        ssh.run_resilient(f"{compose_cmd} build web", use_sudo=use_sudo, stream=True)
        ok("Building frontend bundle (Vite + React)...")
        ssh.run_resilient(f"{compose_cmd} build frontend", use_sudo=use_sudo, stream=True)
        ok("Starting isolated BotDelus containers...")
        ssh.run_resilient(f"{compose_cmd} up -d --no-build --remove-orphans", use_sudo=use_sudo, stream=True)

        ok("Waiting for API & Frontend health check...")
        healthy = False
        for _ in range(100):
            rc, resp, _ = ssh.run(f"curl -fsS http://127.0.0.1:{web_port}/health/ 2>/dev/null || true", check=False)
            if '"ok"' in resp:
                healthy = True
                break
            time.sleep(3)
        if not healthy:
            docker_runner(f"{compose_cmd} logs --tail=60", check=False, stream=True)
            fail("BotDelus containers did not pass /health/ check in time.")
        ok("Container health verified!")

        ok("Seeding billing plans & BotDelus Academy (3-language)...")
        docker_runner(
            f"{compose_cmd} exec -T web python manage.py shell -c "
            "\"from apps.billing.plans import seed_plans; from apps.academy.content import seed_academy; seed_plans(); seed_academy()\"",
            check=False,
        )
        docker_runner("docker image prune -f >/dev/null 2>&1 || true", check=False)

        step(7, total_steps, f"Configuring Nginx + HTTPS ({cfg['domain']}) & Final Verification")
        ssl_ready = configure_nginx_and_ssl(ssh, cfg, web_port)
        if ssl_ready:
            ok("Registering Telegram Wallet & Bot webhooks...")
            docker_runner(f"{compose_cmd} exec -T web python manage.py setup_wallet_bot", check=False, stream=True)
            docker_runner(
                f"{compose_cmd} exec -T web python manage.py shell -c "
                "\"from apps.bots.models import Bot; from apps.bots.services import ensure_webhook; "
                "[ensure_webhook(b) for b in Bot.objects.alive().exclude(telegram_token_encrypted='') if b.is_live]\"",
                check=False,
            )
            proto = "https"
        else:
            proto = "http"

        verify_url = f"{proto}://{cfg['domain']}/api/v1/meta/?lang=tg"
        rc_ext, meta_out, _ = ssh.run(f"curl -fsS -k {shlex.quote(verify_url)} 2>/dev/null || curl -fsS http://127.0.0.1:{web_port}/api/v1/meta/?lang=tg", check=False)
        if rc_ext == 0 and '"tg"' in meta_out:
            ok(f"Live verification PASSED! Site URL: {proto}://{cfg['domain']}")
        else:
            warn(f"Local container is healthy on 127.0.0.1:{web_port}, external check returned: {meta_out[:200]}")

        # External client-perspective HTTPS check from deployer host
        try:
            req = urllib.request.Request(f"{proto}://{cfg['domain']}/health/", headers={"User-Agent": "BotDelus-Deploy/1.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                ext_body = r.read().decode("utf-8", errors="replace")
                if r.status == 200 and '"ok"' in ext_body:
                    ok(f"Public Cloudflare HTTPS edge check PASSED ({proto}://{cfg['domain']}/health/ -> 200 OK)")
        except Exception as exc:
            warn(f"Public edge check ({proto}://{cfg['domain']}/health/) note: {exc}")

        print(f"\n\033[92m★ BotDelus deployed cleanly -> {proto}://{cfg['domain']}\033[0m")
    finally:
        ssh.close()


if __name__ == "__main__":
    main()
