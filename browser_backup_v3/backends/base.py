"""
backends/base.py — Abstract StorageBackend + local/S3/SFTP implementations.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

from logger import get_logger

log = get_logger()


# ─────────────────────────────────────────────────────────────────────────────
# Abstract base
# ─────────────────────────────────────────────────────────────────────────────

class StorageBackend(ABC):
    """Abstract storage backend for pushing/pulling archives."""
    name: str = "abstract"

    @abstractmethod
    def push(self, local_path: Path, remote_name: str) -> bool:
        """Upload *local_path* to remote storage under *remote_name*."""

    @abstractmethod
    def pull(self, remote_name: str, local_path: Path) -> bool:
        """Download *remote_name* from remote storage to *local_path*."""

    @abstractmethod
    def list_archives(self, prefix: str = "") -> list[str]:
        """Return a list of remote archive names matching *prefix*."""

    @abstractmethod
    def delete(self, remote_name: str) -> bool:
        """Delete *remote_name* from remote storage."""

    def available(self) -> bool:
        """Return True if this backend's dependencies are installed."""
        return True


# ─────────────────────────────────────────────────────────────────────────────
# Local filesystem backend
# ─────────────────────────────────────────────────────────────────────────────

class LocalBackend(StorageBackend):
    """Stores archives on the local filesystem (the default backend)."""
    name = "local"

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def push(self, local_path: Path, remote_name: str) -> bool:
        import shutil
        dest = self.base_dir / remote_name
        try:
            shutil.copy2(str(local_path), str(dest))
            log.info("Local: copied %s → %s", local_path.name, dest)
            return True
        except OSError as exc:
            log.error("Local push failed: %s", exc)
            return False

    def pull(self, remote_name: str, local_path: Path) -> bool:
        import shutil
        src = self.base_dir / remote_name
        if not src.exists():
            log.error("Local pull: not found %s", src)
            return False
        try:
            shutil.copy2(str(src), str(local_path))
            return True
        except OSError as exc:
            log.error("Local pull failed: %s", exc)
            return False

    def list_archives(self, prefix: str = "") -> list[str]:
        try:
            return sorted(
                f.name for f in self.base_dir.iterdir()
                if f.name.startswith(prefix or "browser_backup_")
            )
        except OSError:
            return []

    def delete(self, remote_name: str) -> bool:
        p = self.base_dir / remote_name
        try:
            p.unlink()
            return True
        except OSError as exc:
            log.error("Local delete failed: %s", exc)
            return False


# ─────────────────────────────────────────────────────────────────────────────
# AWS S3 backend
# ─────────────────────────────────────────────────────────────────────────────

class S3Backend(StorageBackend):
    """
    Store archives in an AWS S3 bucket.
    Requires: pip install boto3
    """
    name = "s3"

    def __init__(self, bucket: str, prefix: str = "browser_backups/",
                 region: Optional[str] = None,
                 access_key: Optional[str] = None,
                 secret_key: Optional[str] = None) -> None:
        self.bucket     = bucket
        self.prefix     = prefix.rstrip("/") + "/"
        self._region    = region
        self._access    = access_key
        self._secret    = secret_key
        self._client    = None

    def available(self) -> bool:
        try:
            import boto3
            return True
        except ImportError:
            return False

    def _client_(self):
        if self._client is None:
            import boto3
            kwargs: dict = {}
            if self._region:
                kwargs["region_name"] = self._region
            if self._access:
                kwargs["aws_access_key_id"]     = self._access
                kwargs["aws_secret_access_key"] = self._secret
            self._client = boto3.client("s3", **kwargs)
        return self._client

    def push(self, local_path: Path, remote_name: str) -> bool:
        key = self.prefix + remote_name
        try:
            self._client_().upload_file(str(local_path), self.bucket, key)
            log.info("S3: uploaded s3://%s/%s", self.bucket, key)
            return True
        except Exception as exc:
            log.error("S3 push failed: %s", exc)
            return False

    def pull(self, remote_name: str, local_path: Path) -> bool:
        key = self.prefix + remote_name
        try:
            self._client_().download_file(self.bucket, key, str(local_path))
            return True
        except Exception as exc:
            log.error("S3 pull failed: %s", exc)
            return False

    def list_archives(self, prefix: str = "") -> list[str]:
        try:
            resp = self._client_().list_objects_v2(
                Bucket=self.bucket, Prefix=self.prefix + prefix)
            return [
                obj["Key"][len(self.prefix):]
                for obj in resp.get("Contents", [])
            ]
        except Exception as exc:
            log.error("S3 list failed: %s", exc)
            return []

    def delete(self, remote_name: str) -> bool:
        key = self.prefix + remote_name
        try:
            self._client_().delete_object(Bucket=self.bucket, Key=key)
            return True
        except Exception as exc:
            log.error("S3 delete failed: %s", exc)
            return False


# ─────────────────────────────────────────────────────────────────────────────
# SFTP backend
# ─────────────────────────────────────────────────────────────────────────────

class SFTPBackend(StorageBackend):
    """
    Store archives on a remote server via SFTP.
    Requires: pip install paramiko
    """
    name = "sftp"

    def __init__(self, host: str, username: str, remote_dir: str = "~/browser_backups",
                 port: int = 22, key_path: Optional[str] = None,
                 password: Optional[str] = None) -> None:
        self.host       = host
        self.username   = username
        self.remote_dir = remote_dir
        self.port       = port
        self.key_path   = key_path
        self.password   = password

    def available(self) -> bool:
        try:
            import paramiko
            return True
        except ImportError:
            return False

    def _connect(self):
        import paramiko
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        kwargs: dict = {"hostname": self.host, "username": self.username, "port": self.port}
        if self.key_path:
            kwargs["key_filename"] = self.key_path
        if self.password:
            kwargs["password"] = self.password
        ssh.connect(**kwargs)
        return ssh, ssh.open_sftp()

    def push(self, local_path: Path, remote_name: str) -> bool:
        try:
            ssh, sftp = self._connect()
            remote = f"{self.remote_dir}/{remote_name}"
            try:
                sftp.mkdir(self.remote_dir)
            except IOError:
                pass
            sftp.put(str(local_path), remote)
            sftp.close(); ssh.close()
            log.info("SFTP: uploaded %s → %s:%s", local_path.name, self.host, remote)
            return True
        except Exception as exc:
            log.error("SFTP push failed: %s", exc)
            return False

    def pull(self, remote_name: str, local_path: Path) -> bool:
        try:
            ssh, sftp = self._connect()
            sftp.get(f"{self.remote_dir}/{remote_name}", str(local_path))
            sftp.close(); ssh.close()
            return True
        except Exception as exc:
            log.error("SFTP pull failed: %s", exc)
            return False

    def list_archives(self, prefix: str = "") -> list[str]:
        try:
            ssh, sftp = self._connect()
            entries = sftp.listdir(self.remote_dir)
            sftp.close(); ssh.close()
            return sorted(e for e in entries if e.startswith(prefix or "browser_backup_"))
        except Exception as exc:
            log.error("SFTP list failed: %s", exc)
            return []

    def delete(self, remote_name: str) -> bool:
        try:
            ssh, sftp = self._connect()
            sftp.remove(f"{self.remote_dir}/{remote_name}")
            sftp.close(); ssh.close()
            return True
        except Exception as exc:
            log.error("SFTP delete failed: %s", exc)
            return False
