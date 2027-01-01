# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import os
import sys
import threading
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LAB), str(LAB / os.environ.get("S5_SRC", "starter"))]

import make_fpg  # noqa: E402
from simboard import Board, Server  # noqa: E402


@pytest.fixture(scope="session")
def fpg(tmp_path_factory):
    """The practice design, and one built with the ZCU208's clock numbers."""
    d = tmp_path_factory.mktemp("fpg")
    (d / "good.fpg").write_bytes(make_fpg.build())
    (d / "zcu208.fpg").write_bytes(make_fpg.build(250, 125))
    return d


@pytest.fixture
def board_server():
    """Start simulated boards on free ports: board_server(fault) returns the port."""
    running = []

    def start(fault="none", **kw):
        server = Server(Board(fault, **kw), port=0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        running.append(server)
        return server.server_address[1]

    yield start
    for server in running:
        server.shutdown()
        server.server_close()
