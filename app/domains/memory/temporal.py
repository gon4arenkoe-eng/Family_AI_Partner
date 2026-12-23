from datetime import datetime

from .models import MemoryObject


def is_valid_at(memory: MemoryObject, moment: datetime) -> bool:
    if memory.valid_from is not None and memory.valid_from > moment:
        return False
    return not (
        memory.valid_until is not None
        and memory.valid_until < moment
    )
