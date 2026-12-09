from __future__ import annotations

import base64
import csv
import io
import json
import os
import time
import urllib.error
import urllib.request
from urllib.parse import quote
from dataclasses import asdict, dataclass
from typing import Any, Iterable


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.status = status


class InfraiClient:
    def __init__(self, api_key: str | None = None, base_url: str = "https://api.infrai.cc"):
        self.api_key = api_key or os.environ.get("INFRAI_API_KEY", "")
        if not self.api_key:
            raise ValueError("INFRAI_API_KEY is required")
        self.base_url = base_url.rstrip("/")
        self.created_buckets: set[str] = set()

    def call(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        payload = None if body is None else json.dumps(body).encode()
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        for attempt in range(4):
            request = urllib.request.Request(self.base_url + path, data=payload, headers=headers, method=method)
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    status, raw, retry_after = response.status, response.read(), None
            except urllib.error.HTTPError as error:
                status, raw, retry_after = error.code, error.read(), error.headers.get("Retry-After")
            except urllib.error.URLError as error:
                raise ConnectionError(str(error)) from error
            envelope = json.loads(raw.decode() or "{}")
            if envelope.get("ok"):
                return envelope.get("data")
            if status == 429 and attempt < 3:
                delay = float(retry_after) if retry_after else 2**attempt
                time.sleep(delay)
                continue
            error = envelope.get("error") or {"code": "REQUEST_FAILED"}
            raise InfraiError(str(error.get("code", "REQUEST_FAILED")), error, status)
        raise InfraiError("REQUEST_FAILED", {}, 429)

    def create_bucket(self, name: str) -> Any:
        result = self.call("POST", "/v1/storage/bucket/create", {"name": name})
        self.created_buckets.add(name)
        return result

    def cleanup_report(self, bucket: str, key: str = "reports/devtools.csv") -> None:
        bucket_path = quote(bucket, safe="")
        key_path = quote(key, safe="/")
        try:
            self.call("DELETE", f"/v1/storage/object/delete/{bucket_path}/{key_path}")
        except InfraiError as error:
            if error.status != 404:
                raise
        remaining = self.call("GET", f"/v1/storage/object/list/{bucket_path}")
        if key in json.dumps(remaining):
            raise RuntimeError(f"Object deletion was not verified: {key}")
        self.call("DELETE", f"/v1/storage/bucket/delete/{bucket_path}")
        try:
            self.call("GET", f"/v1/storage/object/list/{bucket_path}")
        except InfraiError as error:
            if error.status == 404:
                return
            raise
        raise RuntimeError(f"Bucket deletion was not verified: {bucket}")

    def presign(self, bucket: str, key: str, operation: str, content_type: str | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {"op": operation, "expires_seconds": 900, "idempotency_key": key}
        if content_type:
            body["content_type"] = content_type
        if operation == "get":
            body["response_disposition"] = "attachment"
        return self.call("POST", f"/v1/storage/object/presign/{bucket}/{key}", body)


@dataclass(frozen=True)
class BuildEvent:
    build_id: str
    branch: str
    status: str
    duration_seconds: int


@dataclass(frozen=True)
class ReleaseOperation:
    release_id: str
    environment: str
    action: str
    actor: str


@dataclass(frozen=True)
class DeveloperDiagnostic:
    diagnostic_id: str
    severity: str
    message: str
    component: str


def render_csv(builds: Iterable[BuildEvent], releases: Iterable[ReleaseOperation], diagnostics: Iterable[DeveloperDiagnostic]) -> bytes:
    rows = []
    for item in builds:
        rows.append({"kind": "build", **asdict(item)})
    for item in releases:
        rows.append({"kind": "release", **asdict(item)})
    for item in diagnostics:
        rows.append({"kind": "diagnostic", **asdict(item)})
    fields = ["kind", "build_id", "branch", "status", "duration_seconds", "release_id", "environment", "action", "actor", "diagnostic_id", "severity", "message", "component"]
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")


def create_download_link(client: InfraiClient, bucket: str, key: str, csv_bytes: bytes) -> str:
    client.create_bucket(bucket)
    # The storage.object.presign capability supplies both upload and download URLs.
    upload = client.presign(bucket, key, "put", "text/csv")
    request = urllib.request.Request(upload["url"], data=csv_bytes, method="PUT", headers={"Content-Type": "text/csv"})
    with urllib.request.urlopen(request, timeout=30):
        pass
    download = client.presign(bucket, key, "get")
    return str(download["url"])


def export_report(client: InfraiClient, builds: list[BuildEvent], releases: list[ReleaseOperation], diagnostics: list[DeveloperDiagnostic], bucket: str = "devtools-reports") -> str:
    key = "reports/devtools.csv"
    return create_download_link(client, bucket, key, render_csv(builds, releases, diagnostics))
