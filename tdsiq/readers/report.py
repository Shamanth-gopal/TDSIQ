"""What each reader did with its file: rows read, rows skipped and why, problems found."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class IngestReport:
    source: str
    rows_read: int = 0
    skipped: list = field(default_factory=list)   # (row number, reason)
    notes: list = field(default_factory=list)
    issues: list = field(default_factory=list)    # problems that stop or weaken the run

    def summary(self) -> str:
        s = f"{self.source}: {self.rows_read} rows read"
        if self.skipped:
            s += f", {len(self.skipped)} skipped ({', '.join(sorted({r for _, r in self.skipped}))})"
        return s
