# Ship a downloadable devtools report

This Python service turns build events, release operations, and developer diagnostics into one CSV download. Infrai keeps the integration to one key and a pair of storage calls: the service uploads bytes with a short-lived presigned URL, then returns a separate signed URL for the browser.

## Run the workflow

Create an Infrai key, then export it before running the example:

```bash
export INFRAI_API_KEY=your-key
python3 run_export.py
```

The startup path creates a unique `devtools-...` bucket, writes `reports/devtools.csv`, and prints the bucket name and download link. Use `--bucket NAME` to choose a name. Keep the printed name for cleanup.

Run a temporary demo that downloads the report and deletes the object and bucket in a `finally` block:

```bash
python3 run_export.py --cleanup
```

To remove a retained report later, run `python3 run_export.py --bucket NAME --cleanup-only`. Cleanup uses the object and bucket delete routes, checks the object listing, and verifies that listing the deleted bucket returns 404. These cleanup routes are additional to the two creation/signing capabilities.

## Read the code from a Next.js angle

The `export_report` function is the server action you would call from a Next.js route after collecting events. `BuildEvent`, `ReleaseOperation`, and `DeveloperDiagnostic` are typed request models; `render_csv` makes the business decision visible by assigning each row a workflow `kind`.

`InfraiClient` decodes the `{ok, data, error, metadata}` envelope before interpreting HTTP status. It uses explicit methods, an environment-provided Bearer key, exponential retry for rate limits, and an idempotency key on presign requests. The presign endpoint receives `bucket` and `key` in its path; the body selects `op` and `expires_seconds`.

## Verify the decision locally

The focused test checks that one input set produces build, release, and diagnostic rows in that order:

```bash
python3 -m pip install pytest
python3 -m pytest -q
```

For a real upload, `python3 run_export.py` should print an HTTPS URL that downloads `devtools.csv`.

## Before you deploy: Python Devtools CSV Download

The code stays simple on purpose — here's what to set up before going live: The details below apply to Python Devtools CSV Download.

**Account & key**

**Python Devtools CSV Download:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Python Devtools CSV Download: Storage**
- **Python Devtools CSV Download:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Python Devtools CSV Download:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
