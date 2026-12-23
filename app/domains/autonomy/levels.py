from __future__ import annotations

from enum import IntEnum


class AutonomyLevel(IntEnum):
    BLOCKED = -1
    MANUAL = 0
    ASSISTED = 1
    SUPERVISED = 2
    CONDITIONAL = 3
    HIGH = 4

    @property
    def code(self) -> str:
        return {
            AutonomyLevel.BLOCKED: "A-1",
            AutonomyLevel.MANUAL: "A0",
            AutonomyLevel.ASSISTED: "A1",
            AutonomyLevel.SUPERVISED: "A2",
            AutonomyLevel.CONDITIONAL: "A3",
            AutonomyLevel.HIGH: "A4",
        }[self]

    @classmethod
    def from_code(cls, code: str) -> AutonomyLevel:
        mapping = {
            "A-1": cls.BLOCKED,
            "A0": cls.MANUAL,
            "A1": cls.ASSISTED,
            "A2": cls.SUPERVISED,
            "A3": cls.CONDITIONAL,
            "A4": cls.HIGH,
        }
        try:
            return mapping[code.upper()]
        except KeyError as exc:
            raise ValueError(f"unknown autonomy level: {code}") from exc
