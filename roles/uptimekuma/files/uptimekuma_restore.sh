#!/bin/bash
set -Eeuo pipefail
umask 077

archive=$1
image=$2
data_dir=$3
mode=$4
parent=$(dirname -- "$data_dir")
scratch=
container=
phase="preflight"

finish() {
    local result=$?
    trap - EXIT
    if [[ -n "$container" ]]; then docker rm -f "$container" >/dev/null || true; fi
    if [[ -n "$scratch" ]]; then rm -rf -- "$scratch" || true; fi
    if (( result != 0 )); then echo "Uptime Kuma restore failed during $phase" >&2; fi
    exit "$result"
}
trap finish EXIT

case "$mode" in
    activate|rehearse) ;;
    *) echo "Expected activate or rehearse" >&2; exit 2 ;;
esac

scratch_parent=/var/tmp
if [[ "$mode" == activate ]]; then
    scratch_parent=$parent
    exec 9>"$parent/.uptimekuma-restore.lock"
    flock -n 9
fi

if [[ ! -f "$archive" || ! -r "$archive" ]]; then
    echo "Cannot read Kuma backup archive: $archive" >&2
    exit 1
fi

image_id=$(docker image inspect --format '{{.Id}}' "$image")
archive_digest=$(sha256sum < "$archive")
fingerprint="$image_id ${archive_digest%% *}"
if [[ "$mode" == activate && ( -e "$data_dir" || -L "$data_dir" ) ]]; then
    if [[ ! -L "$data_dir" && -d "$data_dir/mariadb/kuma" && -f "$data_dir/db-config.json" &&
          -f "$data_dir/.uptimekuma-restore" &&
          "$(cat "$data_dir/.uptimekuma-restore")" == "$fingerprint" ]]; then
        echo "Existing Kuma data matches the requested restore"
        exit 0
    fi
    echo "Existing Kuma data does not match the requested restore" >&2
    exit 1
fi

phase="archive validation"
scratch=$(mktemp -d "$scratch_parent/.uptimekuma-restore.XXXXXXXX")
cp -- "$archive" "$scratch/archive.tar.gz"
[[ "$(sha256sum < "$scratch/archive.tar.gz")" == "$archive_digest" ]]
mkdir "$scratch/unpacked"
/usr/local/bin/uptimekuma_archive.py "$scratch/archive.tar.gz" "$scratch/unpacked"
work="$scratch/unpacked"
[[ "$(cat "$work/image-id")" == "$image_id" ]]

phase="isolated MariaDB initialization"
mkdir -m 0700 -- "$work/assets/mariadb" "$work/assets/run"
chmod -R go-rwx -- "$work/assets"
chown -R 1000:1000 -- "$work/assets"
isolated=(--pull=never --network=none --user=node -v "$work/assets:/app/data:Z")
docker run --rm "${isolated[@]}" --entrypoint mariadb-install-db "$image" \
    --user=node --auth-root-socket-user=node --auth-root-authentication-method=socket \
    --datadir=/app/data/mariadb >/dev/null
container=$(docker run -d "${isolated[@]}" --entrypoint mariadbd "$image" \
    --skip-networking --event-scheduler=OFF --datadir=/app/data/mariadb \
    --socket=/app/data/run/mariadb.sock --pid-file=/app/data/run/mysqld.pid)
client=(--no-defaults --protocol=socket --socket=/app/data/run/mariadb.sock --user=node)
ready=false
for attempt in {1..60}; do
    if docker exec "$container" mariadb "${client[@]}" -e 'SELECT 1' >/dev/null 2>&1; then
        ready=true
        break
    fi
    sleep 1
done
[[ "$ready" == true ]]

phase="database import"
docker exec -i "$container" mariadb "${client[@]}" < "$work/kuma.sql" \
    >/dev/null 2>"$scratch/import.log"

phase="database validation"
docker exec -i "$container" mariadb "${client[@]}" --batch kuma <<'SQL'
SELECT COUNT(*) AS monitors FROM monitor;
SELECT COUNT(*) AS history_rows FROM heartbeat;
SELECT COUNT(*) AS users FROM user;
SELECT COUNT(*) AS notification_bindings FROM monitor_notification;
SELECT COUNT(*) AS schema_indexes FROM information_schema.statistics WHERE table_schema = 'kuma';
SELECT monitor.id AS monitor_id, MAX(heartbeat.time) AS latest_heartbeat
FROM monitor LEFT JOIN heartbeat ON heartbeat.monitor_id = monitor.id GROUP BY monitor.id;
SQL
[[ "$(docker exec "$container" mariadb "${client[@]}" --batch --skip-column-names kuma \
    -e "SELECT EXISTS(SELECT 1 FROM user) AND EXISTS(SELECT 1 FROM monitor) AND EXISTS(SELECT 1 FROM heartbeat)")" == 1 ]]
docker exec "$container" mariadb-admin "${client[@]}" shutdown
[[ "$(docker wait "$container")" == 0 ]]
docker rm "$container" >/dev/null
container=
rm -rf -- "$work/assets/run"

if [[ "$mode" == activate ]]; then
    phase="data publication"
    printf '%s\n' "$fingerprint" > "$work/assets/.uptimekuma-restore"
    mv -nT -- "$work/assets" "$data_dir"
    [[ ! -e "$work/assets" ]]
    echo "Restored Kuma data published"
else
    echo "Isolated Kuma database restore verified"
fi
