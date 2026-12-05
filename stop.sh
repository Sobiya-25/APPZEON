#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_DIR="$ROOT_DIR/.appzeon-pids"

stop_group() {
    local name="$1"
    local pid_file="$PID_DIR/$name.pid"

    if [[ ! -f "$pid_file" ]]; then
        echo "$name: no PID file; nothing to stop."
        return
    fi

    local pid
    pid="$(cat "$pid_file")"

    if [[ ! "$pid" =~ ^[0-9]+$ ]] || [[ "$pid" -le 1 ]]; then
        echo "$name: invalid PID file; removing it."
        rm -f "$pid_file"
        return
    fi

    if kill -0 -- "-$pid" 2>/dev/null; then
        echo "Stopping $name process group ($pid)..."
        kill -TERM -- "-$pid" 2>/dev/null || true

        for _ in {1..10}; do
            if ! kill -0 -- "-$pid" 2>/dev/null; then
                break
            fi
            sleep 1
        done

        if kill -0 -- "-$pid" 2>/dev/null; then
            echo "$name did not stop gracefully; forcing shutdown..."
            kill -KILL -- "-$pid" 2>/dev/null || true
        fi
    else
        echo "$name is already stopped."
    fi

    rm -f "$pid_file"
}

echo "========== APPZEON SHUTDOWN =========="

stop_group frontend
stop_group backend

rmdir "$PID_DIR" 2>/dev/null || true

echo "APPZEON shutdown completed."
