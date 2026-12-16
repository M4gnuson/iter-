#!/bin/sh
set -eu
umask 077
export PGHOST=db PGDATABASE=iter PGUSER=iter
export PGPASSWORD="$(cat /run/secrets/db_password)"
case "$BACKUP_KEEP_DAYS" in ''|*[!0-9]*|0) exit 2 ;; esac
kind=manual
if [ "${1:-}" = schedule ]; then
  kind=auto
  while true; do
    day=$(date -u +%F)
    if ! ls "/backups/auto-$day-"*.dump >/dev/null 2>&1 &&
       psql -Atc 'SELECT version_num FROM alembic_version' 2>/dev/null | grep -q .; then
      sh /dump.sh auto
    fi
    if ls "/backups/auto-$day-"*.dump >/dev/null 2>&1; then sleep 1800; else sleep 10; fi
  done
fi
if [ "${1:-}" = auto ]; then kind=auto; fi
file="/backups/$kind-$(date -u +%F-%H%M%S)-$$.dump"
trap 'rm -f "$file.part"' EXIT
pg_dump -Fc --no-owner --no-acl -f "$file.part"
pg_restore -f /dev/null "$file.part"
mv "$file.part" "$file"
echo "Saved $file"
if [ "$kind" = auto ]; then
  find /backups -type f -name 'auto-*.dump' -mtime "+$BACKUP_KEEP_DAYS" -delete
fi
