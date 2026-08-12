#!/bin/bash

PROXY_URL="http://127.0.0.1:7890"

proxy_status() {
    if [ -n "${CODEX_HOME:-}" ]; then
        echo "  CODEX_HOME=${CODEX_HOME:-}"
    else
        echo "Proxy is disabled."
    fi
}

proxy_on() {
    export CODEX_HOME="$(pwd)/.codex"
    proxy_status
}

proxy_off() {
    unset CODEX_HOME
    proxy_status
}

if [ "${BASH_SOURCE[0]}" = "$0" ]; then
    echo "Please source this script so it can update the current shell:"
    echo "  source ./proxy.sh on"
    echo "  source ./proxy.sh off"
    echo "  source ./proxy.sh status"
    exit 1
fi

case "${1:-status}" in
    on|enable|start)
        proxy_on
        ;;
    off|disable|stop)
        proxy_off
        ;;
    status)
        proxy_status
        ;;
    *)
        echo "Usage: source ./proxy.sh {on|off|status}"
        return 1
        ;;
esac
