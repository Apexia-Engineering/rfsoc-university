# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The lab's Dockerfile passes its own checker, and the checker catches each mistake."""
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import check_dockerfile as cd  # noqa: E402

GOOD = (LAB / "Dockerfile").read_text(encoding="utf-8")


def test_the_pattern_is_clean():
    assert cd.problems(GOOD) == []


@pytest.mark.parametrize(
    ("line", "word"),
    [
        ("ENV XILINXD_LICENSE_FILE=2100@lic-server", "sets a license"),
        ("ARG LM_LICENSE_FILE=1702@localhost", "sets a license"),
        ("COPY Xilinx.lic /root/.Xilinx/", "license file in a layer"),
        ("COPY ${INSTALLER} /tmp/installer.tar\nRUN tar -xf /tmp/installer.tar && rm /tmp/installer.tar", "installer in a layer"),
        ("COPY vivado-installer/ /vivado-installer/", "installer in a layer"),
        ("FROM ubuntu", "no fixed version"),
        ("FROM ubuntu:latest", "no fixed version"),
    ],
)
def test_each_mistake_is_caught(line, word):
    found = cd.problems(GOOD + "\n" + line + "\n")
    assert len(found) == 1 and word in found[0]


def test_ignore_file_keeps_licenses_and_installers_out():
    ignored = (LAB / ".dockerignore").read_text(encoding="utf-8").split("\n")
    assert {"*.lic", "*.tar", "*.bin"} <= set(ignored)


def test_mentions_in_comments_are_fine():
    assert cd.problems("FROM ubuntu:24.04\n# COPY Xilinx.lic /root\n") == []


@pytest.mark.parametrize(
    "line",
    [
        "FROM ubuntu:noble",
        "FROM ubuntu@sha256:0123abcd",
        "ADD --checksum=sha256:0123 https://example.org/tool.tar.gz /opt",
        "RUN --mount=type=bind,from=installer,target=/mnt/installer /mnt/installer/xsetup -h",
    ],
)
def test_harmless_lines_are_left_alone(line):
    assert cd.problems(line) == []
