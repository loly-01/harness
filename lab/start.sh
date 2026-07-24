#!/usr/bin/env bash
# lab/start.sh - MiniHarness Web 一键启动
#
# 同时启动：
#   - 后端 FastAPI (port 8000, SSE)
#   - 前端 Vite dev server (port 5173, React + HMR)
#
# 日志写到 lab/.runtime/ 目录
# 停止所有： ./start.sh stop
# 重启所有： ./start.sh restart
# 查看状态： ./start.sh status

set -e

LAB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$LAB_DIR/web_backend"
FRONTEND_DIR="$LAB_DIR/frontend"
RUNTIME_DIR="$LAB_DIR/.runtime"
LOG_DIR="$RUNTIME_DIR/logs"
PID_DIR="$RUNTIME_DIR/pids"

BACKEND_PID_FILE="$PID_DIR/backend.pid"
FRONTEND_PID_FILE="$PID_DIR/frontend.pid"

mkdir -p "$LOG_DIR" "$PID_DIR"

CMD="${1:-start}"

is_running() {
  local pid_file="$1"
  [[ -f "$pid_file" ]] || return 1
  local pid
  pid=$(cat "$pid_file" 2>/dev/null || echo "")
  [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null
}

start_one() {
  local name="$1"
  local pid_file="$2"
  local log_file="$3"
  shift 3
  if is_running "$pid_file"; then
    echo "  ✓ $name already running (pid=$(cat "$pid_file"))"
    return 0
  fi
  echo "  → starting $name..."
  # 用 nohup + & + disown 让进程脱离 shell session（关键！否则 shell 退出时被杀）
  nohup "$@" > "$log_file" 2>&1 &
  local pid=$!
  disown "$pid" 2>/dev/null || true
  echo "$pid" > "$pid_file"
  # 等待 1 秒确认进程没立刻死
  sleep 1
  if kill -0 "$pid" 2>/dev/null; then
    echo "  ✓ $name started (pid=$pid, log=$log_file)"
  else
    echo "  ✗ $name failed to start (see $log_file)"
    rm -f "$pid_file"
    return 1
  fi
}

stop_one() {
  local name="$1"
  local pid_file="$2"
  if is_running "$pid_file"; then
    local pid
    pid=$(cat "$pid_file")
    echo "  → stopping $name (pid=$pid)..."
    kill "$pid" 2>/dev/null || true
    sleep 1
    if kill -0 "$pid" 2>/dev/null; then
      kill -9 "$pid" 2>/dev/null || true
    fi
    rm -f "$pid_file"
    echo "  ✓ $name stopped"
  else
    echo "  · $name not running"
    rm -f "$pid_file" 2>/dev/null || true
  fi
}

status_one() {
  local name="$1"
  local pid_file="$2"
  local port="$3"
  if is_running "$pid_file"; then
    echo "  ✓ $name running (pid=$(cat "$pid_file"), port=$port)"
  else
    echo "  ✗ $name NOT running"
  fi
}

BACKEND_PORT="${BACKEND_PORT:-8004}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"

start_backend() {
  echo "▶ Backend (FastAPI :${BACKEND_PORT})"
  start_one "backend" "$BACKEND_PID_FILE" "$LOG_DIR/backend.log" \
    bash -c "cd '$BACKEND_DIR' && exec python -m uvicorn server:app --host 127.0.0.1 --port ${BACKEND_PORT} --log-level info"
}

start_frontend_static() {
  echo "▶ Frontend (static dist via Python http.server :${FRONTEND_PORT})"
  # 先 build（如果 dist 已存在会复用，build 极快）
  if [[ ! -f "$FRONTEND_DIR/dist/index.html" ]]; then
    echo "  → building dist (first time)..."
    (cd "$FRONTEND_DIR" && npm run build >> "$LOG_DIR/build.log" 2>&1)
  fi
  start_one "frontend" "$FRONTEND_PID_FILE" "$LOG_DIR/frontend.log" \
    bash -c "cd '$FRONTEND_DIR/dist' && exec python3 -m http.server ${FRONTEND_PORT} --bind 127.0.0.1"
}

start_frontend_dev() {
  echo "▶ Frontend (Vite dev :5173) — 不稳定，仅作为备选"
  start_one "frontend" "$FRONTEND_PID_FILE" "$LOG_DIR/frontend.log" \
    bash -c "cd '$FRONTEND_DIR' && exec npx vite --host 127.0.0.1 --port 5173"
}

# 默认用 static mode（更稳定）
start_frontend() {
  start_frontend_static
}

case "$CMD" in
  start)
    echo "┌─────────────────────────────────────────┐"
    echo "│   MiniHarness Web - starting all        │"
    echo "└─────────────────────────────────────────┘"
    start_backend
    start_frontend
    echo ""
    echo "✓ All services up."
    echo "  Frontend: http://127.0.0.1:${FRONTEND_PORT}/"
    echo "  Backend:  http://127.0.0.1:${BACKEND_PORT}/"
    echo ""
    echo "  Backend logs: $LOG_DIR/backend.log"
    echo "  Frontend logs: $LOG_DIR/frontend.log"
    echo ""
    echo "Run './start.sh stop' to stop both."
    echo "Override ports: BACKEND_PORT=9000 FRONTEND_PORT=3000 ./start.sh start"
    ;;

  stop)
    echo "Stopping all services..."
    stop_one "frontend" "$FRONTEND_PID_FILE"
    stop_one "backend" "$BACKEND_PID_FILE"
    echo ""
    echo "✓ All stopped."
    ;;

  restart)
    "$0" stop
    sleep 1
    "$0" start
    ;;

  status)
    echo "Service status:"
    status_one "backend" "$BACKEND_PID_FILE" "${BACKEND_PORT}"
    status_one "frontend" "$FRONTEND_PID_FILE" "${FRONTEND_PORT}"
    echo ""
    echo "Logs: $LOG_DIR/"
    ;;

  open-browser)
    # 用 macOS 系统浏览器打开（绕过 Qwen Code 内置 webview 缓存）
    URL="http://127.0.0.1:${FRONTEND_PORT}"
    echo "Opening $URL in your system browser (Safari/Chrome)..."
    echo "IMPORTANT: Do NOT use Qwen Code's built-in preview."
    if [[ "$(uname)" == "Darwin" ]]; then
      open "$URL"
    elif [[ "$(uname)" == "Linux" ]]; then
      xdg-open "$URL" 2>/dev/null || echo "Please open $URL manually"
    else
      echo "Please open $URL manually"
    fi
    ;;

  open-incognito)
    # Chrome 隐身窗口（绝对无缓存）
    URL="http://127.0.0.1:${FRONTEND_PORT}/?nocache=$(date +%s)"
    echo "Opening Chrome incognito: $URL"
    if [[ "$(uname)" == "Darwin" ]]; then
      open -na "Google Chrome" --args --incognito "$URL"
    else
      echo "Please open Chrome incognito manually: $URL"
    fi
    ;;

  *)
    echo "Usage: $0 {start|stop|restart|status|open-browser|open-incognito}"
    exit 1
    ;;
esac