# Embedded in monitored scripts by Ansible. Empty URLs disable monitoring.
kuma_push() {
    local url=$1 response status
    shift
    [[ -n "$url" ]] || return 0
    response=$(curl -fsS --max-time 10 --write-out $'\n%{http_code}' "$@" "$url") || return 1
    status=${response##*$'\n'}
    if [[ $status != 200 ]] ||
        ! python3 -c 'import json, sys; sys.exit(json.load(sys.stdin).get("ok") is not True)' <<< "${response%$'\n'*}"; then
        echo "Uptime Kuma rejected heartbeat (HTTP $status)" >&2
        return 1
    fi
}
