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

function update_script() {
  header_info
  check_container_storage
  check_container_resources
  if [[ ! -d /opt/spend-tracker ]]; then
    msg_error "No ${APP} Installation Found!"
    exit
  fi
  msg_warn "Updating is not available in this version of ${APP}. Nothing was changed."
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
