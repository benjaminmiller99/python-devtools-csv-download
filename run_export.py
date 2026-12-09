import argparse
import uuid

from src.export_service import BuildEvent, DeveloperDiagnostic, InfraiClient, ReleaseOperation, export_report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bucket", default=f"devtools-{uuid.uuid4().hex[:16]}")
    parser.add_argument("--cleanup", action="store_true", help="Download the report, then delete and verify the test resources")
    parser.add_argument("--cleanup-only", action="store_true", help="Delete and verify resources in --bucket")
    args = parser.parse_args()
    client = InfraiClient()
    print(f"Bucket: {args.bucket}", flush=True)
    if args.cleanup_only:
        client.cleanup_report(args.bucket)
        print("Cleanup verified")
        raise SystemExit(0)
    try:
        link = export_report(
            client,
            [BuildEvent("build-42", "main", "passed", 87)],
            [ReleaseOperation("rel-9", "staging", "promote", "sam")],
            [DeveloperDiagnostic("diag-3", "warning", "Bundle contains a source map", "webpack")],
            bucket=args.bucket,
        )
        print(link, flush=True)
        if args.cleanup:
            import urllib.request
            with urllib.request.urlopen(link, timeout=30) as response:
                assert b"build-42" in response.read()
    finally:
        if args.cleanup and args.bucket in client.created_buckets:
            client.cleanup_report(args.bucket)
            print("Cleanup verified")
