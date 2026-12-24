#!/usr/bin/env bash
# Run on the server: pull, install, restart, and go back if the new version does not answer.
set -euo pipefail
cd /var/www/margaret
old="$(git rev-parse HEAD)"
git pull --ff-only -q origin main
/var/www/margaret-shared/venv/bin/pip -q install -r requirements.txt
sudo install -m 644 deploy/margaret.service /etc/systemd/system/margaret.service
sudo systemctl daemon-reload
sudo systemctl enable -q margaret
sudo systemctl restart margaret
if ! curl -sf -o /dev/null --retry 15 --retry-delay 1 --retry-all-errors http://127.0.0.1:8130/api/health; then
  echo "New version does not answer, going back to $old" >&2
  git reset -q --hard "$old"; sudo systemctl restart margaret; exit 1
fi
echo "Live: $(git rev-parse --short HEAD)"
