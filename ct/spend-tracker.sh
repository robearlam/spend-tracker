#!/usr/bin/env bash
_cs_boot="${COMMUNITY_SCRIPTS_CORE_DIR:-$(dirname "${BASH_SOURCE[0]}")/../../core}/core/build.func"
# shellcheck disable=SC1090 # the shared functions are loaded at run time, from a path or URL
source "$_cs_boot" 2>/dev/null || source <(curl -fsSL "${COMMUNITY_SCRIPTS_CORE_URL:-https://raw.githubusercontent.com/community-scripts/core/main}/core/build.func")
# Copyright (c) 2021-2026 community-scripts ORG
# Author: robearlam/spend-tracker
# License: MIT | https://github.com/community-scripts/ProxmoxVE/raw/main/LICENSE
# Source: https://github.com/robearlam/spend-tracker

APP="Spend Tracker"
var_tags="${var_tags:-finance}"
var_cpu="${var_cpu:-2}"
var_ram="${var_ram:-2048}"
var_disk="${var_disk:-6}"
var_os="${var_os:-debian}"
var_version="${var_version:-13}"
var_arm64="${var_arm64:-no}"
var_unprivileged="${var_unprivileged:-1}"

header_info "$APP"
variables
# The app's name has a space: keep the dash in the hostname and the script names.
NSAPP="spend-tracker"
# shellcheck disable=SC2034 # read by the shared build_container
var_install="${NSAPP}-install"
color
catch_errors

# Succeeds once the app answers its health check, trying for up to 60 seconds.
_st_wait_healthy() {
  local deadline=$((SECONDS + 60))
  while ((SECONDS < deadline)); do
    if curl -fs -o /dev/null --max-time 2 http://127.0.0.1:7736/healthz; then
      return 0
    fi
    sleep 1
  done
  return 1
}

# Puts back the program and database that an unfinished update set aside, then starts the service.
# It also runs with errexit off, so every step reports its own failure.
_st_restore() {
  local db=/var/lib/spend-tracker/spend-tracker.db suffix file
  cd / || return 1
  systemctl stop spend-tracker || return 1
  # Without the set-aside program nothing was changed yet, so there is nothing to put back.
  if [[ -d /opt/spend-tracker.previous ]]; then
    if [[ -e "$db.backup" ]]; then
      rm -f "$db" "$db-wal" "$db-shm" "$db-journal" || return 1
      for suffix in "" -wal -shm -journal; do
        if [[ -e "$db.backup$suffix" ]]; then
          cp -a "$db.backup$suffix" "$db$suffix" || return 1
        fi
      done
    fi
    for file in "$HOME/.spend-tracker" "$HOME/.spend-tracker.pending"; do
      if [[ -e "$file.backup" ]]; then
        cp -a "$file.backup" "$file" || return 1
      else
        rm -f "$file" || return 1
      fi
    done
    # Last, so that an interrupted restore is done again by the next update.
    rm -rf /opt/spend-tracker || return 1
    mv /opt/spend-tracker.previous /opt/spend-tracker || return 1
  fi
  # A release that kept crashing can leave the unit at its start limit.
  systemctl reset-failed spend-tracker || true
  systemctl start spend-tracker || return 1
  _st_wait_healthy
}

# The EXIT trap while the service is stopped for an update; it then runs the shared on_exit.
_st_restore_on_exit() {
  local rc=$?
  trap '' INT TERM # the restore is not interruptible
  set +Eeu
  trap - ERR EXIT
  stop_spinner
  if _st_restore; then
    msg_error "Update to v${_st_new} failed: v${_st_old} has been restored and is running"
  else
    msg_error "Update to v${_st_new} failed: v${_st_old} could not be restarted"
    msg_error "Check the service with: journalctl -u spend-tracker"
  fi
  ((rc == 0)) && rc=1
  (exit "$rc") # the shared on_exit takes the exit status from here
  on_exit
}

function update_script() {
  header_info
  if [[ -d /opt/spend-tracker.previous ]]; then
    msg_warn "An earlier update was interrupted. Restoring the previous version."
    if ! _st_restore; then
      msg_error "The previous version could not be restored. Check: journalctl -u spend-tracker"
      exit 1
    fi
    msg_ok "Restored the previous version"
  fi
  check_container_storage
  check_container_resources
  if [[ ! -d /opt/spend-tracker ]]; then
    msg_error "No ${APP} Installation Found!"
    exit
  fi
  rm -rf /opt/spend-tracker.old

  if check_for_gh_release "spend-tracker" "robearlam/spend-tracker"; then
    setup_uv
    # Program files must be readable by the service user.
    umask 022
    _st_old=unknown
    if [[ -f "$HOME/.spend-tracker" ]]; then
      _st_old="$(<"$HOME/.spend-tracker")"
    fi
    _st_new="${CHECK_UPDATE_RELEASE#v}"

    msg_info "Stopping the service"
    systemctl stop spend-tracker
    trap _st_restore_on_exit EXIT
    msg_ok "Stopped the service"

    msg_info "Backing up the database"
    local db=/var/lib/spend-tracker/spend-tracker.db suffix file
    rm -f "$db.backup" "$db.backup-wal" "$db.backup-shm" "$db.backup-journal"
    for suffix in "" -wal -shm -journal; do
      if [[ -e "$db$suffix" ]]; then
        cp -a "$db$suffix" "$db.backup$suffix"
      fi
    done
    for file in "$HOME/.spend-tracker" "$HOME/.spend-tracker.pending"; do
      rm -f "$file.backup"
      if [[ -e "$file" ]]; then
        cp -a "$file" "$file.backup"
      fi
    done
    msg_ok "Backed up the database"

    mv /opt/spend-tracker /opt/spend-tracker.previous
    fetch_and_deploy_gh_release "spend-tracker" "robearlam/spend-tracker" "tarball"

    # The same build as the install script. Never call it inside a condition: that would
    # switch off errexit and hide a failed step.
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

    msg_info "Starting the service"
    systemctl start spend-tracker
    if ! _st_wait_healthy; then
      msg_error "The new version did not answer within 60 seconds"
      exit 1
    fi
    msg_ok "Started the service"

    mv /opt/spend-tracker.previous /opt/spend-tracker.old
    trap on_exit EXIT
    rm -rf /opt/spend-tracker.old
    msg_ok "Updated ${APP} to v${_st_new}"
  fi
  exit
}

# BEGIN spend-tracker repository override
# The shared scripts fetch install/spend-tracker-install.sh and ct/spend-tracker.sh from here.
_st_scripts="https://raw.githubusercontent.com/robearlam/spend-tracker/main"
if [[ "$COMMUNITY_SCRIPTS_URL" != "$_st_scripts" ]]; then
  export COMMUNITY_SCRIPTS_URL="$_st_scripts"
  if declare -f cs_confirm_source >/dev/null 2>&1; then cs_confirm_source note; fi
fi
# END spend-tracker repository override

start
build_container
description

msg_ok "Completed successfully!\n"
echo -e "${CREATING}${GN}${APP} setup has been successfully initialized!${CL}"
echo -e "${INFO}${YW}Access it using the following URL:${CL}"
echo -e "${GATEWAY}${BGN}http://${IP}:7736${CL}"
