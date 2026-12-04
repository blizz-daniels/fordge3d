from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class ForgeError(Exception):
    code: str
    message: str
    component_id: str | None = None
    recoverable: bool = True
    details: dict[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "error": {
                "code": self.code,
                "message": self.message,
                "component_id": self.component_id,
                "recoverable": self.recoverable,
                "details": self.details or {},
            }
        }

