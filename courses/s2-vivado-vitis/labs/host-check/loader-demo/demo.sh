#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# See the loader refuse a library, and see when a symbolic link does and does not help.
# It works in a temporary folder and touches nothing else. Needs gcc and Ubuntu's libtinfo6.
#   bash demo.sh
set -u
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work" || exit 1
six=$(ldconfig -p | awk '/libtinfo\.so\.6 .*x86-64/ {print $NF; exit}')
[ -n "$six" ] || { echo "no libtinfo.so.6 on this machine"; exit 1; }

# Two stand-ins for the old library. The second one labels its symbols with a version, as
# Ubuntu's own libtinfo5 does. Red Hat's does not.
echo 'int tgetent(char *b, const char *n) { (void)b; (void)n; return 1; }' > lib.c
echo 'NCURSES_TINFO_5.0.19991023 { global: tgetent; };' > versions.map
echo 'int tgetent(char *, const char *); int main(void) { return tgetent(0, "dumb") < -5; }' > prog.c

build() { # name, extra linker flags
  # shellcheck disable=SC2086
  gcc -shared -fPIC -Wl,-soname,libtinfo.so.5 ${2:-} -o libtinfo.so.5 lib.c
  gcc -o "$1" prog.c ./libtinfo.so.5
  rm libtinfo.so.5
}
build plain
build versioned -Wl,--version-script=versions.map

try() { # label, folder with a libtinfo.so.5, program
  out=$(LD_LIBRARY_PATH="$2" "./$3" 2>&1) && echo "$1, $3 program: runs" || echo "$1, $3 program: ${out/$work\//}"
}
mkdir link && ln -s "$six" link/libtinfo.so.5
for p in plain versioned; do
  try "no libtinfo.so.5" "$work/none" "$p"
  try "a link to version 6" "$work/link" "$p"
done
