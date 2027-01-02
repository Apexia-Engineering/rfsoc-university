# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""One thread owns the instrument. Everybody else gets its newest result.

Your file. Below is the simplest thing that works with one browser: every request makes its own
run. Open a second browser and it falls apart. Two requests start the same core at once, one
slow reader holds everybody up, and nobody can say which settings a spectrum was made with.

Rewrite it:
  1. start() starts one thread, and only that thread calls instrument.run(), back to back.
  2. It keeps the newest Block and wakes the readers (threading.Condition).
  3. get() waits for a block with seq > after and settings_id >= settings, and gives the newest.
  4. change() and reset() hand their work to that thread, which does it between two runs.
     change() returns the number of the new settings. Refuse an avg_log2 that is not 0 to 16.
  5. An exception from the instrument lands in self.error, and the thread tries again.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
from protocol import Block  # noqa: E402


class Publisher:
    def __init__(self, instrument, avg_log2: int = 4):
        self.instrument = instrument
        self.avg_log2, self.settings_id = avg_log2, 0
        self.newest: Block | None = None
        self.error: str | None = None
        self.runs, self.run_seconds = 0, 0.0

    def start(self) -> None:
        pass

    def stop(self) -> None:
        pass

    def get(self, after: int = 0, settings: int = 0, timeout: float = 10.0) -> Block | None:
        begin = time.monotonic()
        power, status = self.instrument.run(self.avg_log2)
        self.runs += 1
        self.run_seconds += time.monotonic() - begin
        return Block(self.runs, self.avg_log2, status, time.time_ns(), self.instrument.fs_hz, self.instrument.nco_hz,
                     self.instrument.simulated, self.settings_id, power)

    def change(self, avg_log2: int | None = None, nco_hz: float | None = None, tones=None) -> int:
        if avg_log2 is not None:
            self.avg_log2 = avg_log2
        if nco_hz is not None:
            self.instrument.retune(nco_hz)
        if tones is not None:
            self.instrument.connect(tones)
        return self.settings_id

    def reset(self) -> int:
        """Clear the sticky bits. Returns how many runs were finished before that."""
        self.instrument.reset()
        self.run_seconds = 0.0
        return self.runs
