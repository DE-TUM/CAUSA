#!/usr/bin/env bash
# matlab_lock.sh: the shared MATLAB lock for all sessions on this machine (protocol of 2026-10-01).
#
#   Only one MATLAB process may run at a time.
#   1. Create:  atomic (noclobber). The lock names its owner: session id, pid (MSYS) and winpid (Windows),
#               start time, and a random token.
#   2. Release: delete the lock ONLY if its token is yours.
#   3. Stale:   a lock is stale ONLY if its owning pid no longer exists AND no MATLAB process runs.
#   4. Log:     every removal (own release, stale removal) and every refusal is appended to the log.
#
# Usage (SESSION is your session id, e.g. the Claude session id):
#   matlab_lock.sh run     --session SESSION [--note TEXT] -- CMD ARGS...   wait, lock, run CMD, release own lock
#   matlab_lock.sh acquire --session SESSION [--note TEXT] [--no-wait]      take the lock (token kept for release)
#   matlab_lock.sh release --session SESSION                                release, only if the lock is ours
#   matlab_lock.sh status                                                   lock content, owner liveness, MATLAB procs
#   matlab_lock.sh stale   [--remove] --session SESSION                     check staleness; remove (logged) only if stale
#
# Environment (tests only; never set these for real runs):
#   MATLAB_LOCK      lock path      (default ~/matlab.lock)
#   MATLAB_LOCK_LOG  log path       (default ~/matlab.lock.log)
#   MATLAB_LOCK_FAKE_MATLAB=0|1     pretend no / some MATLAB is running
#   MATLAB_LOCK_POLL seconds between polls (default 20)
#   MATLAB_LOCK_TOKDIR where own tokens are kept (default ~/.matlab_lock_tokens)
#
# Exit codes: 0 ok; 2 usage; 3 busy (with --no-wait); 4 not owner; 5 not stale; CMD's code under `run`.

set -u
LOCK="${MATLAB_LOCK:-$HOME/matlab.lock}"
LOG="${MATLAB_LOCK_LOG:-$HOME/matlab.lock.log}"
POLL="${MATLAB_LOCK_POLL:-20}"
TOKDIR="${MATLAB_LOCK_TOKDIR:-$HOME/.matlab_lock_tokens}"

now()  { date '+%Y-%m-%dT%H:%M:%S%z'; }
log()  { printf '%s\t%s\n' "$(now)" "$*" >> "$LOG"; }
die()  { echo "matlab_lock: $2" >&2; exit "$1"; }
field() { sed -n "s/^$1: //p" "$LOCK" 2>/dev/null | head -1; }

matlab_running() {
    case "${MATLAB_LOCK_FAKE_MATLAB:-}" in 0) return 1 ;; 1) return 0 ;; esac
    tasklist //FI "IMAGENAME eq MATLAB.exe" 2>/dev/null | grep -qi 'matlab\.exe'
}

# alive PID: true if PID exists as an MSYS pid or as a Windows pid (both columns of ps -W, and tasklist).
alive() {
    local p="$1"
    [ -n "$p" ] && [ "$p" -eq "$p" ] 2>/dev/null || return 1
    ps -W 2>/dev/null | awk -v p="$p" 'NR>1 && ($1==p || $4==p) {f=1} END {exit !f}' && return 0
    tasklist //FI "PID eq $p" 2>/dev/null | grep -q " $p " && return 0
    return 1
}

owner_alive() {   # true if any recorded owner pid is alive; a lock with no parseable pid counts as alive
    local pid winpid
    pid="$(field pid)"; winpid="$(field winpid)"
    if [ -z "$pid" ] && [ -z "$winpid" ]; then return 0; fi
    alive "$pid" && return 0
    alive "$winpid" && return 0
    return 1
}

write_lock() {    # atomic create; sets TOKEN on success
    local session="$1" note="$2"
    TOKEN="$(date +%s%N)-$$-$RANDOM$RANDOM"
    local winpid; winpid="$(cat /proc/$$/winpid 2>/dev/null || echo '')"
    ( set -o noclobber
      printf 'session: %s\npid: %s\nwinpid: %s\nhost: %s\nstarted: %s\ntoken: %s\nrun: %s\n' \
        "$session" "$$" "$winpid" "$(hostname)" "$(now)" "$TOKEN" "$note" > "$LOCK" ) 2>/dev/null
}

save_token() { mkdir -p "$TOKDIR"; printf '%s\n' "$TOKEN" > "$TOKDIR/$1"; }

acquire() {       # acquire SESSION NOTE WAIT(1/0)
    local session="$1" note="$2" wait="$3"
    while :; do
        if ! matlab_running && [ ! -e "$LOCK" ]; then
            if write_lock "$session" "$note"; then
                if matlab_running; then          # someone started MATLAB without the lock between check and create
                    rm -f "$LOCK"; log "acquire-backoff	session=$session	reason=MATLAB started without lock"
                else
                    save_token "$session"; log "acquire	session=$session	pid=$$	token=$TOKEN	run=$note"
                    return 0
                fi
            fi
        fi
        [ "$wait" = 1 ] || return 3
        sleep "$POLL"
    done
}

release() {       # release SESSION [TOKEN]
    local session="$1" tok="${2:-}"
    [ -n "$tok" ] || tok="$(cat "$TOKDIR/$session" 2>/dev/null || echo '')"
    if [ ! -e "$LOCK" ]; then
        log "release-missing	session=$session	(lock already gone; nothing removed)"; rm -f "$TOKDIR/$session"; return 0
    fi
    if [ -n "$tok" ] && [ "$(field token)" = "$tok" ]; then
        local rec=""; grep -q '(re-created)$' "$LOCK" && rec="	(lock had been re-created during the run)"
        rm -f "$LOCK"; rm -f "$TOKDIR/$session"
        log "release	session=$session	token=$tok$rec"; return 0
    fi
    log "release-refused	session=$session	lock-owner=$(field session)	(token mismatch; lock left in place)"
    return 4
}

stale() {         # stale SESSION REMOVE(1/0)
    local session="$1" remove="$2"
    [ -e "$LOCK" ] || { echo "no lock"; return 5; }
    if owner_alive; then echo "not stale: owner pid $(field pid)/$(field winpid) alive"; return 5; fi
    if matlab_running; then echo "not stale: MATLAB is running"; return 5; fi
    echo "stale: owner $(field session) pid $(field pid)/$(field winpid) gone, no MATLAB running"
    if [ "$remove" = 1 ]; then
        log "stale-remove	by=$session	content=$(tr '\n' '|' < "$LOCK")"
        rm -f "$LOCK"
    fi
    return 0
}

status() {
    if [ -e "$LOCK" ]; then
        echo "lock: $LOCK"; sed 's/^/  /' "$LOCK"
        if owner_alive; then echo "owner: alive"; else echo "owner: gone"; fi
    else
        echo "lock: none"
    fi
    if matlab_running; then echo "MATLAB: running"; tasklist //FI "IMAGENAME eq MATLAB.exe" 2>/dev/null | grep -i matlab; else echo "MATLAB: none"; fi
}

run() {           # run SESSION NOTE CMD...
    local session="$1" note="$2"; shift 2
    acquire "$session" "$note" 1
    local mytok="$TOKEN"
    trap 'release "'"$session"'" "'"$mytok"'" >/dev/null' EXIT
    # Guard: if our lock disappears while CMD runs, someone else removed it; re-create it with our content.
    ( while :; do
        sleep "$POLL"
        if [ ! -e "$LOCK" ]; then
            ( set -o noclobber
              printf 'session: %s\npid: %s\nwinpid: %s\nhost: %s\nstarted: %s\ntoken: %s\nrun: %s (re-created)\n' \
                "$session" "$$" "$(cat /proc/$$/winpid 2>/dev/null)" "$(hostname)" "$(now)" "$mytok" "$note" > "$LOCK" ) 2>/dev/null \
              && log "recreate	session=$session	token=$mytok	(lock vanished while our run was active)"
        fi
      done ) </dev/null >/dev/null 2>&1 &
    local guard=$!
    "$@"; local rc=$?
    kill "$guard" 2>/dev/null
    pkill -P "$guard" 2>/dev/null || true      # its pending sleep
    wait "$guard" 2>/dev/null
    log "run-exit	session=$session	rc=$rc"
    return "$rc"
}

# ------------------------------------------------------------------ CLI
cmd="${1:-}"; shift || true
SESSION=""; NOTE=""; WAIT=1; REMOVE=0
while [ $# -gt 0 ]; do
    case "$1" in
        --session) SESSION="$2"; shift 2 ;;
        --note) NOTE="$2"; shift 2 ;;
        --no-wait) WAIT=0; shift ;;
        --remove) REMOVE=1; shift ;;
        --) shift; break ;;
        *) die 2 "unknown argument: $1" ;;
    esac
done
case "$cmd" in
    run)     [ -n "$SESSION" ] && [ $# -gt 0 ] || die 2 "run needs --session and -- CMD"
             run "$SESSION" "${NOTE:-$*}" "$@" ;;
    acquire) [ -n "$SESSION" ] || die 2 "acquire needs --session"
             acquire "$SESSION" "$NOTE" "$WAIT"; rc=$?; [ $rc = 0 ] && echo "acquired (token saved for release)"; exit $rc ;;
    release) [ -n "$SESSION" ] || die 2 "release needs --session"; release "$SESSION" ;;
    stale)   [ -n "$SESSION" ] || die 2 "stale needs --session"; stale "$SESSION" "$REMOVE" ;;
    status)  status ;;
    *)       sed -n '2,24p' "$0"; exit 2 ;;
esac
