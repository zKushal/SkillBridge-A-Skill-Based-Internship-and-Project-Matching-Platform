#!/bin/sh
# Make the bind-mounted private data and model folders writable for the unprivileged app user, then drop root.
set -e
if [ "$(id -u)" = "0" ]; then
  for d in /data/uploads /data/resumes /data/organization_documents /data/opportunity_images /models; do
    mkdir -p "$d"
    if [ "$(stat -c %u "$d")" != "1000" ]; then chown -R skillbridge:skillbridge "$d" 2>/dev/null || true; fi
  done
  export HOME=/home/skillbridge
  exec setpriv --reuid=skillbridge --regid=skillbridge --init-groups "$@"
fi
exec "$@"
