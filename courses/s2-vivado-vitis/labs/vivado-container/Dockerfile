# syntax=docker/dockerfile:1
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# A pattern for putting Vivado in a container. It holds no AMD software: you bring the unpacked
# installer, and the image you build is for your own use. Do not push it to a public registry.
#
#   docker build --build-context installer=$HOME/amd/unpacked -t vivado:2026.1 .
#   docker run --rm -it -e XILINXD_LICENSE_FILE=2100@lic-server -v "$PWD":/work -w /work vivado:2026.1

# 22.04 is on AMD's list, and it still has the real libtinfo5 that the tools ask for (module 2).
FROM ubuntu:22.04

ARG DEBIAN_FRONTEND=noninteractive
ARG VERSION=2026.1

# What the tools load at run time. installLibs.sh, in the installer's top folder, is AMD's own list.
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      ca-certificates git locales make python3 zip unzip \
      libfontconfig1 libfreetype6 libncurses5 libtinfo5 \
      libx11-6 libxext6 libxi6 libxrender1 libxtst6 \
 && locale-gen en_US.UTF-8 \
 && rm -rf /var/lib/apt/lists/*
ENV LANG=en_US.UTF-8

# The installer is mounted for this one step. It never becomes a layer, so it adds nothing to the
# image. A COPY followed by rm would leave all of it inside.
COPY install_config.txt /tmp/install_config.txt
RUN --mount=type=bind,from=installer,target=/mnt/installer,rw \
    /mnt/installer/xsetup --agree XilinxEULA,3rdPartyEULA --batch Install \
      --config /tmp/install_config.txt \
 && test -f /tools/Xilinx/${VERSION}/Vivado/settings64.sh

# Every command runs with the tools on the PATH.
RUN printf '#!/bin/bash\nsource /tools/Xilinx/%s/Vivado/settings64.sh\nexec "$@"\n' "${VERSION}" > /usr/local/bin/with-vivado \
 && chmod +x /usr/local/bin/with-vivado

# No license here, on purpose. It arrives at run time with -e XILINXD_LICENSE_FILE=port@server.
WORKDIR /work
ENTRYPOINT ["/usr/local/bin/with-vivado"]
CMD ["bash"]
