#!/usr/bin/env bash
# opencode-wrapper.sh — Wrap the OpenCode CLI so AIKB closeout runs on exit.
#
# Add to your shell config:
#   source /path/to/AIKB/_tools/memory-pipeline/opencode-wrapper.sh
#
# This defines a shell function named `opencode` that calls the real OpenCode
# binary, then launches aikb-session-stop.sh after OpenCode exits.
#
# Note: zsh has no BASH_SOURCE; inside a sourced file its $0 is the file path.
# Without the fallback, zsh resolved the stop script against $PWD, found
# nothing, and returned early — so `opencode` was never wrapped.
#
# Uses `command opencode` (not a stored path): after re-sourcing,
# `command -v opencode` returns the function name, which would recurse.

_AIKB_MP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
_AIKB_STOP_SCRIPT="$_AIKB_MP_DIR/aikb-session-stop.sh"

if ! command -v opencode &>/dev/null || [[ ! -x "$_AIKB_STOP_SCRIPT" ]]; then
  return 0 2>/dev/null || exit 0
fi

opencode() {
  command opencode "$@"
  local _exit=$?
  # Background + stdin from /dev/null: the stop script `read`s a JSON payload,
  # and a background read from the terminal gets SIGTTIN-suspended.
  AIKB_AGENT="${AIKB_AGENT:-OpenCode}" bash "$_AIKB_STOP_SCRIPT" </dev/null &
  return $_exit
}
