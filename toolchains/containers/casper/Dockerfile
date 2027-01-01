# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# RFSoC University CASPER container: the tested stack for the RFSoC 4x2.
# Ubuntu 20.04 + Python 3.8 + mlib_devel + casperfpga. MATLAB, Simulink and
# Vivado/Model Composer are licensed products: install them on the host and
# mount them in. See README.md in this folder.
#
#   docker build -t rfsocu-casper:m2022a toolchains/containers/casper
#   docker run --rm -it \
#     -v /opt/MATLAB/R2022a:/opt/MATLAB/R2022a:ro \
#     -v /tools/Xilinx:/tools/Xilinx:ro \
#     -e XILINXD_LICENSE_FILE=2100@license-server \
#     -e DISPLAY -v /tmp/.X11-unix:/tmp/.X11-unix \
#     -v "$PWD":/work -w /work rfsocu-casper:m2022a

FROM ubuntu:20.04

ARG DEBIAN_FRONTEND=noninteractive
ARG MLIB_BRANCH=m2022a
ARG MATLAB_ROOT=/opt/MATLAB/R2022a
ARG XILINX_ROOT=/tools/Xilinx/Vivado/2023.1
# Model Composer's install path differs between releases and install choices:
# look for the folder on your machine and override with --build-arg if needed.
ARG COMPOSER_ROOT=/tools/Xilinx/Model_Composer/2023.1
# The device tree sources must match the Vivado release.
ARG DT_BRANCH=xlnx_rel_v2023.1

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      ca-certificates git make build-essential locales \
      python3.8 python3.8-venv python3-pip \
      libtinfo5 libncurses5 libx11-6 libxext6 libxrender1 libxtst6 libxi6 \
      libfreetype6 fontconfig libgtk-3-0 xvfb device-tree-compiler \
 && locale-gen en_US.UTF-8 \
 && rm -rf /var/lib/apt/lists/*

ENV LANG=en_US.UTF-8
ENV VIRTUAL_ENV=/opt/casper-venv
ENV PATH=/opt/casper-venv/bin:$PATH

# Toolflow and board library, on the branch the RFSoC 4x2 was tested with.
RUN git clone --depth 1 -b ${MLIB_BRANCH} https://github.com/casper-astro/mlib_devel.git /opt/casper/mlib_devel \
 && git clone --depth 1 -b ${DT_BRANCH} https://github.com/Xilinx/device-tree-xlnx.git /opt/casper/device-tree-xlnx \
 && python3.8 -m venv /opt/casper-venv \
 && pip install --no-cache-dir --upgrade pip \
 && pip install --no-cache-dir -r /opt/casper/mlib_devel/requirements.txt

# startsg.local points the toolflow at the mounted MATLAB and Vivado. The backend is
# vitis, not vivado: a design with data converters also needs the device tree overlay
# (.dtbo) that only the vitis step writes.
RUN cd /opt/casper/mlib_devel \
 && printf '%s\n' \
      "export MATLAB_PATH=${MATLAB_ROOT}" \
      "export XILINX_PATH=${XILINX_ROOT}" \
      "export COMPOSER_PATH=${COMPOSER_ROOT}" \
      "export PLATFORM=lin64" \
      "export JASPER_BACKEND=vitis" \
      "export XLNX_DT_REPO_PATH=/opt/casper/device-tree-xlnx" \
      > startsg.local

LABEL org.opencontainers.image.title="rfsocu-casper" \
      org.opencontainers.image.description="RFSoC University CASPER toolflow (MATLAB and Vivado mounted from host)" \
      org.opencontainers.image.licenses="MIT"

WORKDIR /work
CMD ["bash"]
