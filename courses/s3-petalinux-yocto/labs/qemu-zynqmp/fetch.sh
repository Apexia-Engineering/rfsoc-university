#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# Download Debian's arm64 kernel, the ZCU102 device tree and a static BusyBox from Debian's
# permanent archive, and check them. Needs curl and dpkg-deb (or ar and tar).
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p downloads && cd downloads

base=https://snapshot.debian.org/archive/debian/20261215T000000Z
images=$base/dists/trixie/main/installer-arm64/current/images
get() { [ -s "$1" ] || curl -fSL --retry 3 -o "$1" "$2"; }

get zynqmp-zcu102-rev1.0.dtb "$images/device-tree/xilinx/zynqmp-zcu102-rev1.0.dtb"
get busybox.deb "$base/pool/main/b/busybox/busybox-static_1.37.0-6+b10_arm64.deb"
get linux.part "$images/netboot/debian-installer/arm64/linux"

sha256sum -c - <<'SUMS'
2b8beb2f26e403ede25eeb1c086f3cde9a9906e047b1f5230c108a4ad647b900  zynqmp-zcu102-rev1.0.dtb
f907596aa4d8756d0cf26295b59cdbed56b30710ebab4b98bca3fa4e793ca19c  busybox.deb
0c57da85c644612106cba32d3528151c73b752ad72eb0f20b898f677406e5e65  linux.part
SUMS

if command -v dpkg-deb >/dev/null; then
  dpkg-deb --fsys-tarfile busybox.deb | tar -xO ./usr/bin/busybox > busybox
else
  ar p busybox.deb data.tar.xz | tar -xJO ./usr/bin/busybox > busybox
fi
chmod +x busybox
mv linux.part linux
echo "downloads/ is ready"
