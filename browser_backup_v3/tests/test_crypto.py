"""test_crypto.py — AES-256-GCM encrypt/decrypt roundtrip."""
import pytest
from pathlib import Path
from core.crypto import encrypt_file, decrypt_file, is_encrypted_archive, crypto_available


@pytest.mark.skipif(not crypto_available(), reason="cryptography not installed")
def test_roundtrip_pbkdf2(tmp_path):
    src = tmp_path / "plain.tar.gz"
    src.write_bytes(b"hello world" * 100)
    enc = tmp_path / "enc.tar.gz.enc"
    dec = tmp_path / "dec.tar.gz"
    encrypt_file(src, enc, "test_password_123!", use_argon2=False)
    assert is_encrypted_archive(enc)
    decrypt_file(enc, dec, "test_password_123!")
    assert dec.read_bytes() == src.read_bytes()


@pytest.mark.skipif(not crypto_available(), reason="cryptography not installed")
def test_wrong_password(tmp_path):
    src = tmp_path / "plain.tar.gz"
    src.write_bytes(b"secret data")
    enc = tmp_path / "enc.tar.gz.enc"
    encrypt_file(src, enc, "correct_password", use_argon2=False)
    with pytest.raises(ValueError, match="Decryption failed"):
        decrypt_file(enc, tmp_path / "out.tar.gz", "wrong_password")


def test_not_encrypted(tmp_path):
    p = tmp_path / "plain.tar.gz"
    p.write_bytes(b"\x1f\x8b\x08" + b"\x00" * 100)
    assert not is_encrypted_archive(p)
