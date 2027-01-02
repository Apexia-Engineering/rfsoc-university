# syntax=docker/dockerfile:1
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# RFSoC University Vivado container: bring your own installer and license.
# AMD's installer cannot be redistributed, so this image is built locally or on
# the licensed CI runner, never published. See README.md in this folder.
#
#   DOCKER_BUILDKIT=1 docker build \
#     --build-arg INSTALLER=FPGAs_AdaptiveSoCs_Unified_SDI_2026.1_XXXX.tar \
#     -t rfsocu-vivado:2026.1 toolchains/containers/vivado
#   docker run --rm -it -e XILINXD_LICENSE_FILE=2100@license-server \
#     -v "$PWD":/work -w /work rfsocu-vivado:2026.1

FROM ubuntu:24.04

ARG DEBIAN_FRONTEND=noninteractive
ARG INSTALLER
ARG VIVADO_VERSION=2026.1
ARG INSTALL_ROOT=/tools/Xilinx

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      ca-certificates locales make git python3 python3-yaml \
      libncurses6 libtinfo6 libx11-6 libxext6 libxrender1 libxtst6 libxi6 \
      libfreetype6 fontconfig libgtk-3-0 xvfb \
 && locale-gen en_US.UTF-8 \
 && rm -rf /var/lib/apt/lists/*

# Ubuntu needs libtinfo.so.5 (AMD answer record 76616). Ubuntu 24.04 ships only
# libtinfo.so.6; the link below is the common workaround. Follow the answer
# record instead if AMD publishes a different fix for this release.
RUN ln -sf /lib/x86_64-linux-gnu/libtinfo.so.6 /lib/x86_64-linux-gnu/libtinfo.so.5

ENV LANG=en_US.UTF-8

# Batch install. install_config.txt selects Vivado + Vitis and trims device
# families to Zynq UltraScale+ (MPSoC and RFSoC). Regenerate it for a new release:
#   ./xsetup -b ConfigGen
# and check the EULA names `xsetup --help` asks for before changing --agree.
# The installer is mounted, not copied: a COPY would leave its whole size in the image
# even after a later rm.
COPY install_config.txt /tmp/install_config.txt
RUN --mount=type=bind,source=${INSTALLER},target=/mnt/installer.tar \
    mkdir /tmp/inst \
 && tar -xf /mnt/installer.tar -C /tmp/inst --strip-components=1 \
 && /tmp/inst/xsetup --agree XilinxEULA,3rdPartyEULA --batch Install \
      --config /tmp/install_config.txt --location ${INSTALL_ROOT} \
 && rm -rf /tmp/inst

# From 2026.1 Vivado will not launch without a license file. Pass one at run
# time (XILINXD_LICENSE_FILE=port@server or a mounted .lic); never bake it in.
RUN echo "source ${INSTALL_ROOT}/${VIVADO_VERSION}/Vivado/settings64.sh" >> /etc/bash.bashrc

WORKDIR /work
CMD ["bash"]
