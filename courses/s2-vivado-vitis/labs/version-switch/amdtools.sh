# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# shellcheck shell=bash
#
# Pick one installed Vivado or Vitis for this shell, and no other.
#   source amdtools.sh          (or add that line to ~/.bashrc)
#   amdtools                    list what is installed
#   amdtools vivado 2026.1      set up this shell for it
#   amdtools vitis 2026.1
#
# It looks under AMD_ROOTS, which you may set, and knows both folder layouts:
#   <root>/2025.1/Vivado/settings64.sh     2025.1 and later
#   <root>/Vivado/2023.1/settings64.sh     before 2025.1

: "${AMD_ROOTS:=/tools/Xilinx /opt/Xilinx $HOME/Xilinx}"

_amdtools_find() {  # product version -> path of its settings64.sh
  local product=$1 version=$2 root f
  for root in $AMD_ROOTS; do
    for f in "$root/$version/$product/settings64.sh" "$root/$product/$version/settings64.sh"; do
      [ -f "$f" ] && { echo "$f"; return 0; }
    done
  done
  return 1
}

_amdtools_list() {
  local root f
  for root in $AMD_ROOTS; do
    for f in "$root"/20*/*/settings64.sh "$root"/*/20*/settings64.sh; do
      [ -f "$f" ] && echo "$f"
    done
  done | sort -u
}

amdtools() {
  if [ $# -eq 0 ]; then
    _amdtools_list
    return
  fi
  local product version=$2 f
  case $1 in
    vivado) product=Vivado ;;
    vitis) product=Vitis ;;
    vivado_lab) product=Vivado_Lab ;;
    *) echo "amdtools: say vivado, vitis or vivado_lab" >&2; return 2 ;;
  esac
  # A second settings64.sh stacks on top of the first. Half of each version is worse than none.
  if [ -n "${AMDTOOLS_ACTIVE:-}" ] && [ "$AMDTOOLS_ACTIVE" != "$product $version" ]; then
    echo "amdtools: this shell is already set up for $AMDTOOLS_ACTIVE. Open a new one." >&2
    return 1
  fi
  f=$(_amdtools_find "$product" "$version") || {
    echo "amdtools: no $product $version under $AMD_ROOTS" >&2
    return 1
  }
  # shellcheck disable=SC1090
  source "$f"
  export AMDTOOLS_ACTIVE="$product $version"
  echo "amdtools: $AMDTOOLS_ACTIVE from $f"
}
