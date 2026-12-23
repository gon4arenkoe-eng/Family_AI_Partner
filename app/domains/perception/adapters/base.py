from typing import Protocol


class DeviceAdapter(Protocol):
    name: str

    async def discover(self) -> list[dict]: ...

    async def health_check(self) -> dict: ...
