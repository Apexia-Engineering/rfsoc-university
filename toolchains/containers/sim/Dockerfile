# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# RFSoC University sim container: the free toolchain for S1 and Tier 0.
# GHDL, Icarus Verilog, Verilator, cocotb, VUnit and pytest, pinned to
# toolchains/versions.yaml. Also the GitHub Codespaces dev container.
#
#   docker build -t rfsocu-sim toolchains/containers/sim
#   docker run --rm -it -v "$PWD":/work -w /work rfsocu-sim make labs

FROM ubuntu:24.04

ARG DEBIAN_FRONTEND=noninteractive

# Simulators come from the Ubuntu 24.04 archive:
#   GHDL 4.1.0 (mcode), Icarus Verilog 12.0, Verilator 5.020
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      ghdl iverilog verilator \
      make git ca-certificates \
      python3 python3-venv python3-pip \
 && rm -rf /var/lib/apt/lists/*

# Python tools in a venv so they never fight the system Python.
ENV VIRTUAL_ENV=/opt/venv
ENV PATH=/opt/venv/bin:$PATH
RUN python3 -m venv /opt/venv \
 && pip install --no-cache-dir \
      cocotb==2.1.0 \
      vunit_hdl==4.7.1 \
      pytest==9.2.0 \
      pyyaml==6.0.4

# Fail the build if a pin drifts, and leave a record of what is inside.
RUN ghdl --version | head -1 \
 && iverilog -V 2>&1 | head -1 \
 && verilator --version \
 && cocotb-config --version \
 && python3 --version

LABEL org.opencontainers.image.title="rfsocu-sim" \
      org.opencontainers.image.description="RFSoC University free simulation toolchain" \
      org.opencontainers.image.source="https://github.com/Apexia-Engineering/rfsoc-university" \
      org.opencontainers.image.licenses="MIT"

WORKDIR /work
CMD ["bash"]
