# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""One thread owns the instrument. Everybody else gets its newest result."""
from __future__ import annotations

import queue
import sys
import threading
import time
from concurrent.futures import Future
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
from protocol import Block  # noqa: E402


class Publisher:
    def __init__(self, instrument, avg_log2: int = 4):
        self.instrument = instrument                # only the measuring thread touches it
        self.avg_log2, self.settings_id = avg_log2, 0
        self.newest: Block | None = None
        self.error: str | None = None
        self.runs, self.run_seconds = 0, 0.0
        self.changed = threading.Condition()        # guards `newest`, and wakes the readers
        self.jobs: queue.SimpleQueue = queue.SimpleQueue()      # changes, done between two runs
        self.stopping = False
        self.thread = threading.Thread(target=self._measure, daemon=True)

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self.stopping = True
        self.thread.join()

    # ------------------------------------------------------- in the measuring thread
    def _measure(self) -> None:
        """Back to back, whether anybody listens or not."""
        while not self.stopping:
            while not self.jobs.empty():
                job, action = self.jobs.get()
                try:
                    job.set_result(action())
                except Exception as e:              # noqa: BLE001   it belongs to whoever asked
                    job.set_exception(e)
            begin = time.monotonic()
            try:
                power, status = self.instrument.run(self.avg_log2)
            except Exception as e:                  # noqa: BLE001   a dead instrument must not end the server
                self.error = f"{type(e).__name__}: {e}"
                time.sleep(0.2)
                continue
            i, took = self.instrument, time.monotonic() - begin
            self.runs += 1
            self.run_seconds += max(took, (1 << self.avg_log2) * 4096 / i.fs_hz)    # a model is faster than samples
            block = Block(self.runs, self.avg_log2, status, time.time_ns(), i.fs_hz, i.nco_hz, i.simulated,
                          self.settings_id, power)
            self.error = None
            with self.changed:
                self.newest = block
                self.changed.notify_all()

    def _set(self, avg_log2, nco_hz, tones) -> int:
        if nco_hz is not None:
            self.instrument.retune(float(nco_hz))
        if tones is not None:
            self.instrument.connect(tones)
        if avg_log2 is not None:
            self.avg_log2 = avg_log2
        self.settings_id += 1
        return self.settings_id

    def _reset(self) -> int:
        self.instrument.reset()
        self.run_seconds = 0.0
        return self.runs

    # ------------------------------------------------------------ in any other thread
    def _ask(self, action):
        job: Future = Future()
        self.jobs.put((job, action))
        return job.result(timeout=10)

    def get(self, after: int = 0, settings: int = 0, timeout: float = 10.0) -> Block | None:
        """The newest spectrum with seq > after, measured with settings number `settings` or later.
        Waits for it. None after `timeout` seconds."""
        def ready() -> bool:
            b = self.newest
            return b is not None and b.seq > after and b.settings_id >= settings
        with self.changed:
            return self.newest if self.changed.wait_for(ready, timeout) else None

    def change(self, avg_log2: int | None = None, nco_hz: float | None = None, tones=None) -> int:
        """New settings, from the next run on. Returns their number: give it to get()."""
        if avg_log2 is not None and (isinstance(avg_log2, bool) or not isinstance(avg_log2, int) or not 0 <= avg_log2 <= 16):
            raise ValueError("avg_log2 is a whole number from 0 to 16")
        return self._ask(lambda: self._set(avg_log2, nco_hz, tones))

    def reset(self) -> int:
        """Clear the sticky bits. Returns how many runs were finished before that."""
        return self._ask(self._reset)
