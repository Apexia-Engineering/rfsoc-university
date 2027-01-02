# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Overlay files. PYNQ finds overlays/<name>/<name>.bit through the pynq.overlays entry point.

Bitstreams are build products and are not in the repository. After labs/capture-overlay-vivado:

    mkdir -p rfsocu_capture/overlays/capture
    cp ../capture-overlay-vivado/build/capture.{bit,hwh} rfsocu_capture/overlays/capture/
"""
