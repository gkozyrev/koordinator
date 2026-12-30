"""Private, immutable objects. User filenames never become filesystem paths or S3 keys."""
import json
import os
import re
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import boto3
from boto3.exceptions import Boto3Error
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from koordinator.authorization import require
from koordinator.store import CoordinationError


@contextmanager
def storage_errors():
    try:
        yield
    except (OSError, ValueError, TypeError, KeyError, Boto3Error, BotoCoreError, ClientError):
        raise CoordinationError("Storage unavailable") from None


def profiles(scope):
    filename = os.getenv("KOORDINATOR_STORAGE_CONFIG")
    if not filename:
        return {}
    with storage_errors():
        config = json.loads(Path(filename).read_text())
        require(isinstance(config, dict))
        entries = config.get(scope.org, {})
        require(isinstance(entries, dict))
        for key, entry in entries.items():
            require(re.fullmatch(r"[a-z0-9_-]+", key) and key != "local" and isinstance(entry, dict))
        return entries


def default(scope):
    with scope.catalog.connection() as db:
        row = db.execute("SELECT backend FROM storage_default WHERE org=?", (scope.org,)).fetchone()
        return row[0] if row else "local"


def select_default(scope, user, backend):
    require(isinstance(backend, str) and backend)

    def check_admin(db):
        require(db.execute("SELECT 1 FROM administrator WHERE org=? AND login=?", (scope.org, user)).fetchone())

    with scope.catalog.connection() as db:
        check_admin(db)
    storage = Storage(scope, backend)
    with storage_errors():
        if storage.remote:
            storage.client.head_bucket(Bucket=storage.bucket)
        else:
            storage.root.mkdir(mode=0o700, parents=True, exist_ok=True)
            require(os.access(storage.root, os.W_OK | os.X_OK), "Storage unavailable")
    with scope.catalog.connection(write=True) as db:
        check_admin(db)
        db.execute("INSERT INTO storage_default VALUES(?,?) ON CONFLICT(org) DO UPDATE SET backend=excluded.backend",
                   (scope.org, backend))


class Storage:
    def __init__(self, scope, backend=None):
        self.backend = default(scope) if backend is None else backend
        self.prefix = scope.name + "/"
        self.remote = self.backend != "local"
        if not self.remote:
            self.root = Path(os.getenv("KOORDINATOR_STORAGE") or scope.catalog.root / "storage")
            return
        with storage_errors():
            entry = profiles(scope)[self.backend]
            self.bucket = entry["bucket"]
            self.direct = entry.get("direct", True) is True
            require(all(isinstance(entry[k], str) and entry[k] for k in
                        ("bucket", "endpoint", "region", "access_key", "secret_key")))
            self.client = boto3.session.Session().client(
                "s3", endpoint_url=entry["endpoint"], region_name=entry["region"],
                aws_access_key_id=entry["access_key"], aws_secret_access_key=entry["secret_key"],
                config=Config(signature_version="s3v4", s3={"addressing_style": "path"},
                              request_checksum_calculation="when_required", connect_timeout=5,
                              retries={"max_attempts": 2}))

    def key(self):
        return self.prefix + uuid4().hex

    def check(self, key):
        require(re.fullmatch(self.prefix + "[0-9a-f]{32}", key))

    def put(self, source):
        key = self.key()
        with storage_errors():
            if self.remote:
                self.client.upload_fileobj(source, self.bucket, key, ExtraArgs={"ContentDisposition": "attachment"})
            else:
                path = self.root / key
                path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with path.open("xb") as out:
                    while block := source.read(1024 * 1024):
                        out.write(block)
                    out.flush()
                    os.fsync(out.fileno())
        return key

    @contextmanager
    def read(self, key):
        self.check(key)
        with storage_errors():
            stream = (self.client.get_object(Bucket=self.bucket, Key=key)["Body"] if self.remote
                      else (self.root / key).open("rb"))
            try:
                yield stream
            finally:
                stream.close()

    def download(self, key, disposition):
        self.check(key)
        with storage_errors():
            return self.client.generate_presigned_url("get_object", ExpiresIn=300, Params={
                "Bucket": self.bucket, "Key": key, "ResponseContentDisposition": disposition,
                "ResponseContentType": "application/octet-stream"})

    def upload(self, key, size):
        self.check(key)
        with storage_errors():
            return self.client.generate_presigned_url("put_object", ExpiresIn=900, Params={
                "Bucket": self.bucket, "Key": key, "ContentLength": size,
                "ContentDisposition": "attachment", "IfNoneMatch": "*"})

    def verify(self, key, size):
        self.check(key)
        with storage_errors():
            require(self.client.head_object(Bucket=self.bucket, Key=key)["ContentLength"] == size)
