#!/usr/bin/env bash

# Copyright (c) 2021-2026 community-scripts ORG
# Author: robearlam/spend-tracker
# License: MIT | https://github.com/community-scripts/ProxmoxVE/raw/main/LICENSE
# Source: https://github.com/robearlam/spend-tracker

# shellcheck disable=SC1091 # the shared functions arrive in an environment variable
source /dev/stdin <<<"$FUNCTIONS_FILE_PATH"
color
verb_ip6
catch_errors
setting_up_container
network_check
update_os

setup_uv
# Program files must be readable by the service user.
umask 022
fetch_and_deploy_gh_release "spend-tracker" "robearlam/spend-tracker" "tarball"

msg_info "Creating the service user"
if ! id -u spend-tracker >/dev/null 2>&1; then
  useradd --system --user-group --no-create-home --home-dir /nonexistent \
    --shell /usr/sbin/nologin spend-tracker
fi
install -d -o spend-tracker -g spend-tracker -m 0750 /var/lib/spend-tracker
msg_ok "Created the service user"

msg_info "Building Spend Tracker"
cd /opt/spend-tracker || exit 1
export UV_PYTHON_INSTALL_DIR=/opt/spend-tracker/.python
export UV_PYTHON_PREFERENCE=only-managed
export UV_PYTHON=3.12
export UV_COMPILE_BYTECODE=1
# The release tarball has no git history, so the version is passed in.
SETUPTOOLS_SCM_PRETEND_VERSION="$(<"$HOME/.spend-tracker")"
export SETUPTOOLS_SCM_PRETEND_VERSION
$STD uv sync --locked
$STD uv run python scripts/build_assets.py
$STD uv sync --locked --no-dev --no-editable
rm -rf /opt/spend-tracker/node_modules
$STD uv cache clean
msg_ok "Built Spend Tracker"

msg_info "Configuring Spend Tracker"
if [[ ! -f /etc/spend-tracker.env ]]; then
  cat <<'EOF' >/etc/spend-tracker.env
# Optional settings for Spend Tracker, in shell syntax. Updates keep this file.
# After a change run: systemctl restart spend-tracker
#
# Behind an HTTPS reverse proxy, mark the cookies Secure:
# SPEND_TRACKER_SECURE_COOKIES=true
EOF
  chown root:spend-tracker /etc/spend-tracker.env
  chmod 0640 /etc/spend-tracker.env
fi

cat <<'EOF' >/usr/bin/spend-tracker
#!/usr/bin/env bash
# Runs Spend Tracker as its service user with the service's settings.
if [[ -f /etc/spend-tracker.env ]]; then
  set -a
  # shellcheck disable=SC1091 # the settings file exists only in the container
  . /etc/spend-tracker.env
  set +a
fi
export SPEND_TRACKER_DATA_DIR=/var/lib/spend-tracker
cd /var/lib/spend-tracker || exit 1
if [[ $EUID -eq 0 ]]; then
  exec runuser -u spend-tracker -- /opt/spend-tracker/.venv/bin/spend-tracker "$@"
fi
exec /opt/spend-tracker/.venv/bin/spend-tracker "$@"
EOF
chmod 0755 /usr/bin/spend-tracker
msg_ok "Configured Spend Tracker"

msg_info "Creating the service"
cat <<'EOF' >/etc/systemd/system/spend-tracker.service
[Unit]
Description=Spend Tracker
After=network.target

[Service]
User=spend-tracker
Group=spend-tracker
ExecStart=/usr/bin/spend-tracker serve --host 0.0.0.0 --port 7736
Restart=always

[Install]
WantedBy=multi-user.target
EOF
systemctl enable -q --now spend-tracker
msg_ok "Created the service"

motd_ssh
customize
cleanup_lxc
