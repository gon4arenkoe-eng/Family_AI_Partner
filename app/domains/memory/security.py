import json
import os

from cryptography.fernet import Fernet, InvalidToken


class MemoryEncryptionUnavailable(RuntimeError):
    pass


def _fernet() -> Fernet:
    key = os.getenv("MEMORY_ENCRYPTION_KEY")
    if not key:
        raise MemoryEncryptionUnavailable(
            "MEMORY_ENCRYPTION_KEY is required for sensitive memory"
        )
    return Fernet(key.encode("ascii"))


def encrypt_content(content: dict) -> str:
    raw = json.dumps(content, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return _fernet().encrypt(raw).decode("ascii")


def decrypt_content(ciphertext: str) -> dict:
    try:
        raw = _fernet().decrypt(ciphertext.encode("ascii"))
    except InvalidToken as exc:
        raise MemoryEncryptionUnavailable("Sensitive memory cannot be decrypted") from exc
    return json.loads(raw.decode("utf-8"))
