# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# RFSoC University sim container: the free toolchain for S1 and Tier 0.
# GHDL, Icarus Verilog, Verilator, cocotb, VUnit and pytest, pinned to
# toolchains/versions.yaml. Also the GitHub Codespaces dev container.
#
# Build from the repository root (the build reads requirements.txt):
#   docker build -t rfsocu-sim -f toolchains/containers/sim/Dockerfile .
#   docker run --rm -it -v "$PWD":/work -w /work rfsocu-sim make labs

FROM ubuntu:24.04

ARG DEBIAN_FRONTEND=noninteractive

# Simulators come from the Ubuntu 24.04 archive:
#   GHDL 4.1.0 (mcode), Icarus Verilog 12.0, Verilator 5.020
# g++ is not a dependency of the verilator package, but verilator --binary
# compiles the C++ it writes, so it is needed for S1 module 2.
# device-tree-compiler (dtc) and cpio are for the boot and device tree labs of S3
# and 130, tcl for the dry runs of the Vivado scripts in S2, 120 and 130, and
# nodejs for one web page test in 130.
# libpython3-dev brings Python's shared library, which cocotb loads into the
# simulator; without it every cocotb test stops with "Unable to find libpython".
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      ghdl iverilog verilator \
      g++ make git curl ca-certificates \
      device-tree-compiler cpio tcl nodejs \
      python3 python3-venv python3-pip libpython3-dev \
 && rm -rf /var/lib/apt/lists/*

# Python tools in a venv so they never fight the system Python.
ENV VIRTUAL_ENV=/opt/venv
ENV PATH=/opt/venv/bin:$PATH
COPY requirements.txt /tmp/requirements.txt
RUN python3 -m venv /opt/venv \
 && pip install --no-cache-dir -r /tmp/requirements.txt vunit_hdl==4.7.1

# Fail the build if a pin drifts, and leave a record of what is inside.
RUN ghdl --version | head -1 \
 && iverilog -V 2>&1 | head -1 \
 && verilator --version \
 && cocotb-config --version \
 && vsg --version \
 && python3 --version

LABEL org.opencontainers.image.title="rfsocu-sim" \
      org.opencontainers.image.description="RFSoC University free simulation toolchain" \
      org.opencontainers.image.source="https://github.com/Apexia-Engineering/rfsoc-university" \
      org.opencontainers.image.licenses="MIT"

WORKDIR /work
CMD ["bash"]
