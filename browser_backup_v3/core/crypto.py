"""
core/crypto.py — AES-256-GCM encryption with Argon2id key derivation.

File format (encrypted archive .tar.gz.enc):
  ┌──────────────────────────────────────────────────────────┐
  │  4  bytes  │ magic "BBBK"                                │
  │  1  byte   │ format version (0x02)                       │
  │  1  byte   │ KDF type: 0x01=PBKDF2  0x02=Argon2id        │
  │ 16  bytes  │ random salt                                  │
  │  4  bytes  │ KDF params (big-endian uint32)               │
  │ 12  bytes  │ AES-GCM nonce                               │
  │  N  bytes  │ AES-256-GCM ciphertext + 16-byte auth-tag   │
  └──────────────────────────────────────────────────────────┘
"""
from __future__ import annotations

import secrets
import struct
from pathlib import Path

from logger import get_logger

log = get_logger()

MAGIC           = b"BBBK"
FORMAT_VERSION  = 0x02
KDF_PBKDF2      = 0x01
KDF_ARGON2      = 0x02
SALT_LEN        = 16
NONCE_LEN       = 12
KEY_LEN         = 32
PBKDF2_ITERS    = 310_000
# Argon2id params: memory=65536 KiB (64 MB), iterations=3, parallelism=4
ARGON2_MEM      = 65536
ARGON2_ITERS    = 3
ARGON2_PARALLEL = 4
_HEADER_BASE    = 4 + 1 + 1 + SALT_LEN + 4 + NONCE_LEN  # = 38 bytes

try:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    _CRYPTO_OK = True
except ImportError:
    _CRYPTO_OK = False

try:
    from argon2.low_level import hash_secret_raw, Type as Argon2Type
    _ARGON2_OK = True
except ImportError:
    _ARGON2_OK = False


def crypto_available() -> bool:
    return _CRYPTO_OK


def argon2_available() -> bool:
    return _ARGON2_OK and _CRYPTO_OK


# ── Key derivation ────────────────────────────────────────────────────────────

def _derive_key_pbkdf2(password: str, salt: bytes, iters: int) -> bytes:
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=KEY_LEN,
                     salt=salt, iterations=iters)
    return kdf.derive(password.encode("utf-8"))


def _derive_key_argon2(password: str, salt: bytes) -> bytes:
    return hash_secret_raw(
        secret      = password.encode("utf-8"),
        salt        = salt,
        time_cost   = ARGON2_ITERS,
        memory_cost = ARGON2_MEM,
        parallelism = ARGON2_PARALLEL,
        hash_len    = KEY_LEN,
        type        = Argon2Type.ID,
    )


def _derive_key(password: str, salt: bytes, kdf_type: int, kdf_param: int) -> bytes:
    if kdf_type == KDF_ARGON2 and _ARGON2_OK:
        return _derive_key_argon2(password, salt)
    return _derive_key_pbkdf2(password, salt, kdf_param or PBKDF2_ITERS)


# ── Public API ────────────────────────────────────────────────────────────────

def encrypt_file(src: Path, dst: Path, password: str, use_argon2: bool = True) -> None:
    """Encrypt *src* → *dst* with AES-256-GCM."""
    if not _CRYPTO_OK:
        raise RuntimeError("'cryptography' package required: pip install cryptography")

    salt  = secrets.token_bytes(SALT_LEN)
    nonce = secrets.token_bytes(NONCE_LEN)

    if use_argon2 and _ARGON2_OK:
        kdf_type  = KDF_ARGON2
        kdf_param = 0
        key = _derive_key_argon2(password, salt)
    else:
        kdf_type  = KDF_PBKDF2
        kdf_param = PBKDF2_ITERS
        key = _derive_key_pbkdf2(password, salt, PBKDF2_ITERS)

    aes        = AESGCM(key)
    plaintext  = src.read_bytes()
    ciphertext = aes.encrypt(nonce, plaintext, None)

    header = (
        MAGIC
        + bytes([FORMAT_VERSION])
        + bytes([kdf_type])
        + salt
        + struct.pack(">I", kdf_param)
        + nonce
    )
    dst.write_bytes(header + ciphertext)
    log.debug("Encrypted %s → %s (%d → %d bytes)",
              src.name, dst.name, len(plaintext), dst.stat().st_size)


def decrypt_file(src: Path, dst: Path, password: str) -> None:
    """Decrypt an AES-256-GCM encrypted file → *dst*."""
    if not _CRYPTO_OK:
        raise RuntimeError("'cryptography' package required: pip install cryptography")

    data = src.read_bytes()
    if len(data) < _HEADER_BASE:
        raise ValueError("File too small to be a valid encrypted archive.")

    magic = data[:4]
    if magic != MAGIC:
        raise ValueError(f"Not a browser-backup archive (magic={magic!r})")

    version   = data[4]
    kdf_type  = data[5]
    salt      = data[6:6 + SALT_LEN]
    kdf_param = struct.unpack(">I", data[6 + SALT_LEN: 6 + SALT_LEN + 4])[0]
    nonce     = data[6 + SALT_LEN + 4: 6 + SALT_LEN + 4 + NONCE_LEN]
    ciphertext = data[_HEADER_BASE:]

    key = _derive_key(password, salt, kdf_type, kdf_param)
    aes = AESGCM(key)
    try:
        plaintext = aes.decrypt(nonce, ciphertext, None)
    except Exception:
        raise ValueError("Decryption failed — wrong password or corrupted archive.")

    dst.write_bytes(plaintext)
    log.debug("Decrypted %s → %s (%d bytes)", src.name, dst.name, len(plaintext))


def is_encrypted_archive(path: Path) -> bool:
    """Return True if *path* starts with the BBBK magic bytes."""
    try:
        with open(path, "rb") as f:
            return f.read(4) == MAGIC
    except OSError:
        return False
