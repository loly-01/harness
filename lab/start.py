#!/usr/bin/env python3
"""
start.py - MiniHarness Web 一键启动（Python 版，比 start.sh 更稳健）

用法：
  python3 start.py                # 启动后端 + 前端 + 浏览器
  python3 start.py --no-open      # 不自动打开浏览器
  python3 start.py --stop         # 停止所有服务
  BACKEND_PORT=9000 python3 start.py    # 自定义端口

特点：
  - 自动 kill 残留进程
  - 自动 rebuild 前端
  - 后端 FastAPI :8004 (uvicorn)
  - 前端 React build :5173 (python http.server serve dist，避开 vite dev 不稳定)
  - 自动用系统浏览器打开 cache-busting URL
  - 跨平台（macOS / Linux / Windows）
"""

import argparse
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path


LAB_DIR = Path(__file__).resolve().parent
BACKEND_DIR = LAB_DIR / "web_backend"
FRONTEND_DIR = LAB_DIR / "frontend"
RUNTIME_DIR = LAB_DIR / ".runtime"
LOG_DIR = RUNTIME_DIR / "logs"
PID_DIR = RUNTIME_DIR / "pids"

BACKEND_PORT = int(os.environ.get("BACKEND_PORT", "8004"))
FRONTEND_PORT = int(os.environ.get("FRONTEND_PORT", "5173"))


def step(msg: str):
    print(f"\n▶ {msg}")


def ok(msg: str):
    print(f"  ✓ {msg}")


def is_port_open(port: int, host: str = "127.0.0.1", timeout: float = 0.5) -> bool:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect((host, port))
        return True
    except (OSError, socket.timeout):
        return False
    finally:
        s.close()


def wait_for_port(port: int, timeout: float = 15.0) -> bool:
    """Wait for port to start listening (up to timeout seconds)"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        if is_port_open(port):
            return True
        time.sleep(0.3)
    return False


def kill_ports(ports):
    """Kill any process listening on the given ports"""
    for port in ports:
        try:
            result = subprocess.run(
                ["lsof", "-ti", f":{port}"],
                capture_output=True, text=True, timeout=5,
            )
            for pid_str in result.stdout.split():
                try:
                    pid = int(pid_str)
                    print(f"  killing pid={pid} (port {port})")
                    os.kill(pid, signal.SIGKILL)
                except (ValueError, ProcessLookupError, PermissionError):
                    pass
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass


def stop_all():
    """Stop everything (PIDs file + port-based)"""
    step("Stopping all services")

    # Read PIDs from previous run
    for pid_file in [PID_DIR / "backend.pid", PID_DIR / "frontend.pid"]:
        if pid_file.exists():
            try:
                pid = int(pid_file.read_text().strip())
                try:
                    os.kill(pid, signal.SIGTERM)
                    time.sleep(0.5)
                    if is_port_open(BACKEND_PORT if "backend" in pid_file.name else FRONTEND_PORT):
                        os.kill(pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
                ok(f"stopped {pid_file.stem} (pid={pid})")
            except (ValueError, OSError):
                pass
            pid_file.unlink(missing_ok=True)

    kill_ports([BACKEND_PORT, FRONTEND_PORT])
    time.sleep(1)


def build_frontend() -> bool:
    """Build frontend (vite build → dist/)"""
    step("Building frontend (npm run build)")
    if not (FRONTEND_DIR / "node_modules").exists():
        print("  → node_modules missing, running npm install...")
        r = subprocess.run(
            ["npm", "install", "--no-audit", "--no-fund"],
            cwd=FRONTEND_DIR,
            capture_output=True,
        )
        if r.returncode != 0:
            print("  ✗ npm install failed")
            return False
        ok("npm install complete")

    r = subprocess.run(
        ["npm", "run", "build"],
        cwd=FRONTEND_DIR,
        capture_output=True,
        text=True,
    )
    if r.returncode != 0:
        print("  ✗ npm run build failed:")
        print(r.stderr[-1000:])
        return False
    dist_dir = FRONTEND_DIR / "dist"
    n_files = sum(1 for _ in dist_dir.iterdir()) if dist_dir.exists() else 0
    js_bundles = list(dist_dir.glob("assets/index-*.js")) if dist_dir.exists() else []
    ok(f"dist built ({n_files} files, JS={js_bundles[0].name if js_bundles else 'MISSING'})")
    return True


def start_backend():
    """Start FastAPI backend (uvicorn)"""
    step(f"Starting backend (FastAPI :{BACKEND_PORT})")
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_f = open(LOG_DIR / "backend.log", "ab")
    proc = subprocess.Popen(
        [
            "python3", "-m", "uvicorn", "server:app",
            "--host", "127.0.0.1",
            "--port", str(BACKEND_PORT),
            "--log-level", "info",
        ],
        cwd=BACKEND_DIR,
        stdout=log_f,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
    )
    if wait_for_port(BACKEND_PORT):
        ok(f"backend running (pid={proc.pid}, port={BACKEND_PORT})")
        (PID_DIR / "backend.pid").write_text(str(proc.pid))
        return proc
    print(f"  ✗ backend failed to bind :{BACKEND_PORT} (check {LOG_DIR}/backend.log)")
    proc.kill()
    return None


def start_frontend():
    """Serve frontend dist via python http.server (avoid vite dev instability)"""
    step(f"Serving frontend dist (python http.server :{FRONTEND_PORT})")
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_f = open(LOG_DIR / "frontend.log", "ab")
    proc = subprocess.Popen(
        ["python3", "-m", "http.server", str(FRONTEND_PORT), "--bind", "127.0.0.1"],
        cwd=FRONTEND_DIR / "dist",
        stdout=log_f,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
    )
    if wait_for_port(FRONTEND_PORT):
        ok(f"frontend running (pid={proc.pid}, port={FRONTEND_PORT})")
        (PID_DIR / "frontend.pid").write_text(str(proc.pid))
        return proc
    print(f"  ✗ frontend failed to bind :{FRONTEND_PORT}")
    proc.kill()
    return None


def open_browser():
    """Open browser with cache-busting URL"""
    # Cache-busting URL: ?v=timestamp forces browser to reload
    url = f"http://127.0.0.1:{FRONTEND_PORT}/?v={int(time.time())}"
    step(f"Opening browser: {url}")

    if sys.platform == "darwin":
        # Try Chrome first (most likely), fallback to default browser
        try:
            subprocess.run(
                ["open", "-na", "Google Chrome", "--args", "--incognito", url],
                check=False,
                timeout=5,
            )
            ok("opened Chrome incognito")
            return
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        try:
            subprocess.run(["open", url], check=False, timeout=5)
            ok("opened default browser")
        except subprocess.TimeoutExpired:
            pass
    elif sys.platform.startswith("linux"):
        try:
            subprocess.Popen(["xdg-open", url])
            ok("opened default browser (xdg-open)")
        except FileNotFoundError:
            webbrowser.open(url)
            ok("opened via webbrowser")
    else:  # Windows
        webbrowser.open(url)
        ok("opened via webbrowser")


def verify_e2e():
    """Verify SSE end-to-end works"""
    step("Verifying SSE end-to-end (curl)")
    try:
        r = subprocess.run(
            [
                "curl", "-sS", "-m", "25", "-N",
                "-X", "POST", f"http://127.0.0.1:{BACKEND_PORT}/api/chat",
                "-H", "Content-Type: application/json",
                "-d", '{"user_message":"ping"}',
            ],
            capture_output=True, text=True, timeout=30,
        )
        event_count = sum(1 for line in r.stdout.split("\n") if line.startswith("event:"))
        if event_count >= 3:
            ok(f"SSE works ({event_count} events)")
            return True
        print(f"  ✗ SSE returned only {event_count} events")
        return False
    except subprocess.TimeoutExpired:
        print("  ✗ SSE timeout")
        return False


def main():
    parser = argparse.ArgumentParser(description="MiniHarness Web one-click launcher")
    parser.add_argument("--stop", action="store_true", help="Stop all services")
    parser.add_argument("--no-open", action="store_true", help="Don't open browser")
    parser.add_argument("--no-build", action="store_true", help="Skip rebuild (use existing dist)")
    args = parser.parse_args()

    if args.stop:
        stop_all()
        return

    print("=" * 64)
    print("   MiniHarness Web - One-Click Launcher (Python)")
    print("=" * 64)
    print(f"   Backend  : http://127.0.0.1:{BACKEND_PORT}/")
    print(f"   Frontend : http://127.0.0.1:{FRONTEND_PORT}/")
    print(f"   Build    : {'skip' if args.no_build else 'rebuild'}")

    # Step 1: Stop existing
    step(f"Killing any existing services on :{BACKEND_PORT} / :{FRONTEND_PORT}")
    kill_ports([BACKEND_PORT, FRONTEND_PORT])
    time.sleep(1)
    ok("ports cleared")

    # Step 2: Build
    if not args.no_build:
        if not build_frontend():
            print("\n✗ Build failed. Aborting.")
            sys.exit(1)
    else:
        ok("skipping build (using existing dist)")

    # Step 3: Start backend
    backend = start_backend()
    if backend is None:
        sys.exit(1)

    # Step 4: Start frontend
    frontend = start_frontend()
    if frontend is None:
        backend.kill()
        sys.exit(1)

    # Step 5: Verify
    if not verify_e2e():
        print("\n⚠ SSE verification failed (but services are up)")

    # Step 6: Open browser
    if not args.no_open:
        open_browser()
    else:
        print(f"\n→ Open http://127.0.0.1:{FRONTEND_PORT}/ manually")

    print("\n" + "=" * 64)
    print(f"  ✓ ALL READY")
    print(f"  → Frontend: http://127.0.0.1:{FRONTEND_PORT}/")
    print(f"  → Backend:  http://127.0.0.1:{BACKEND_PORT}/api/health")
    print(f"  → Logs:     {LOG_DIR}/")
    print(f"  → Ctrl+C to stop")
    print("=" * 64)

    # Block until Ctrl+C
    try:
        backend.wait()
    except KeyboardInterrupt:
        pass
    finally:
        stop_all()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[stopped]")
        sys.exit(0)