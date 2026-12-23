class SyntheticDeviceAdapter:
    name = "synthetic-device"

    def health_check(self) -> str:
        return "healthy"

    def read(self) -> dict:
        return {"status": "ok"}
