#!/usr/bin/env bash

# Source this file when you want the proxy variables to remain in the
# current shell:
#
#   source scripts/proxy.sh

PROXY_URL="http://10.217.142.137:8080"
NO_PROXY_HOSTS="127.0.0.1,localhost,::1"

export http_proxy="${PROXY_URL}"
export https_proxy="${PROXY_URL}"
export HTTP_PROXY="${PROXY_URL}"
export HTTPS_PROXY="${PROXY_URL}"
export no_proxy="${NO_PROXY_HOSTS}"
export NO_PROXY="${NO_PROXY_HOSTS}"

echo "Proxy enabled: ${PROXY_URL}"
echo "NO_PROXY: ${NO_PROXY_HOSTS}"

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  echo "Note: run 'source scripts/proxy.sh' if you need these exports in your current shell."
fi
