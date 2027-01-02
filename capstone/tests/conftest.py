# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Put capstone/model and capstone/tests on the path, for pytest and for the simulator it starts."""
import os
import sys
from pathlib import Path

CAP = Path(__file__).resolve().parent.parent
for folder in (CAP / "tests", CAP / "model"):
    sys.path.insert(0, str(folder))
os.environ["PYTHONPATH"] = os.pathsep.join(
    [str(CAP / "tests"), str(CAP / "model"), os.environ.get("PYTHONPATH", "")]).rstrip(os.pathsep)
