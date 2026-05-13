from __future__ import annotations
from dataclasses import dataclass
import time
from collections import deque
from typing import Deque, Iterable

@dataclass
class Decision:
    target: int
    reason: str

class CpuAutoPolicy:
    def __init__(self, target=0.65, up_margin=0.10, down_margin=0.20, cooldown_s=20.0, window_s=30.0, sample_every_s=2.0):
        self.target = target
        self.up_margin = up_margin
        self.down_margin = down_margin
        self.cooldown_s = cooldown_s
        self.window_s = window_s
        self.sample_every_s = sample_every_s
        self.buf: Deque[float] = deque(maxlen=max(1, int(window_s / max(0.5, sample_every_s))))
        self.last_ts = 0.0

    def push_samples(self, cpu_samples: Iterable[float]) -> None:
        for v in cpu_samples:
            self.buf.append(max(0.0, min(1.0, v)))

    def maybe_scale(self, workers: int, min_workers: int, max_workers: int | None) -> Decision | None:
        now = time.time()
        if now - self.last_ts < self.cooldown_s:
            return None
        if not self.buf:
            return None
        avg = sum(self.buf) / len(self.buf)
        if avg > (self.target + self.up_margin):
            tgt = workers + 1
            if max_workers is not None:
                tgt = min(tgt, max_workers)
            if tgt != workers:
                self.last_ts = now
                return Decision(tgt, f"cpu_avg {avg:.2f} > {self.target + self.up_margin:.2f}")
        elif workers > min_workers and avg < (self.target - self.down_margin):
            tgt = max(min_workers, workers - 1)
            if tgt != workers:
                self.last_ts = now
                return Decision(tgt, f"cpu_avg {avg:.2f} < {self.target - self.down_margin:.2f}")
        return None
