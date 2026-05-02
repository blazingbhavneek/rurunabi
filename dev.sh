#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PIDS=()

load_env_file() {
  local env_file="$1"

  if [[ ! -f "$env_file" ]]; then
    return 0
  fi

  set -a
  # shellcheck disable=SC1090
  source "$env_file"
  set +a
}

cleanup() {
  local exit_code=$?
  trap - EXIT INT TERM

  for pid in "${PIDS[@]:-}"; do
    kill "$pid" 2>/dev/null || true
  done

  wait 2>/dev/null || true
  exit "$exit_code"
}

wait_for_url() {
  local url="$1"
  local name="$2"
  local attempts="${3:-120}"
  local method="${4:-GET}"

  for ((i = 1; i <= attempts; i += 1)); do
    if curl -fsS -X "$method" "$url" >/dev/null 2>&1; then
      echo "$name ready: $url"
      return 0
    fi
    sleep 1
  done

  echo "Timed out waiting for $name at $url" >&2
  return 1
}

free_port() {
  local port="$1"

  if command -v lsof >/dev/null 2>&1; then
    local pids
    pids="$(lsof -tiTCP:"$port" -sTCP:LISTEN || true)"
    if [[ -n "$pids" ]]; then
      echo "Clearing port $port..."
      # shellcheck disable=SC2086
      kill $pids 2>/dev/null || true
    fi
    return 0
  fi

  if command -v fuser >/dev/null 2>&1; then
    fuser -k "${port}/tcp" 2>/dev/null || true
  fi
}

kill_matching_processes() {
  local pattern="$1"

  if command -v pkill >/dev/null 2>&1; then
    pkill -f "$pattern" 2>/dev/null || true
  fi
}

trap cleanup EXIT INT TERM

load_env_file "$ROOT_DIR/runtime/.env"

kill_matching_processes "next dev --port 7432"
kill_matching_processes "vite --host 127.0.0.1 --port 5173 --strictPort"
kill_matching_processes "tauri dev -c"
kill_matching_processes "uvicorn backend.main:app"

free_port 8000
free_port 5173
free_port 5174
free_port 5175
free_port 5176
free_port 7432

echo "Starting backend agent..."
(
  cd "$ROOT_DIR"
  uv run --project backend uvicorn backend.main:app --reload --port 8000
) &
PIDS+=("$!")

echo "Starting Vite frontend..."
(
  cd "$ROOT_DIR"
  npm run dev:vite -- --host 127.0.0.1 --port 5173 --strictPort
) &
PIDS+=("$!")

echo "Starting CopilotKit runtime..."
(
  cd "$ROOT_DIR"
  npm run runtime:dev
) &
PIDS+=("$!")

wait_for_url "http://127.0.0.1:8000/health" "Backend agent"
wait_for_url "http://127.0.0.1:5173" "Vite frontend"
wait_for_url "http://127.0.0.1:7432/api/copilotkit" "CopilotKit runtime" 120 OPTIONS

echo "Starting Tauri app..."
(
  cd "$ROOT_DIR"
  npm run tauri -- dev -c '{"build":{"beforeDevCommand":"true"}}'
) &
PIDS+=("$!")

wait -n "${PIDS[@]}"
