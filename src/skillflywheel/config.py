from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    db_path: Path = Path("./data/skillflywheel.db")
    workdir: Path = Path("./data/workdir")
    external_calls: bool = False

    @classmethod
    def from_env(cls) -> Config:
        return cls(
            db_path=Path(os.getenv("SKILLFLYWHEEL_DB_PATH", "./data/skillflywheel.db")),
            workdir=Path(os.getenv("SKILLFLYWHEEL_WORKDIR", "./data/workdir")),
            external_calls=os.getenv("SKILLFLYWHEEL_EXTERNAL_CALLS", "false").lower()
            in {"1", "true", "yes"},
        )
