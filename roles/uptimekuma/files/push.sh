# Embedded in each monitored script at Ansible render time.
kuma_push() {
    local url=$1 response status rc
    shift
    [[ -n "$url" ]] || return 0
    if response=$(curl --silent --show-error --max-time 10 --write-out $'\n%{http_code}' "$@" "$url"); then
        status=${response##*$'\n'}
        if [[ "$status" == 200 ]] && python3 -c '
import json, sys
try:
    sys.exit(json.load(sys.stdin).get("ok") is not True)
except (ValueError, AttributeError):
    sys.exit(1)
' <<< "${response%$'\n'*}"; then
            return 0
        fi
        echo "Uptime Kuma rejected heartbeat (HTTP $status or invalid response)" >&2
    else
        rc=$?
        echo "Uptime Kuma heartbeat failed (curl exit $rc)" >&2
    fi
    return 1
}
