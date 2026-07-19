"""Apply the operator-owned R2 lifecycle for ephemeral development bundles."""

from __future__ import annotations

import argparse
import json
from typing import Protocol, cast

import boto3

from robot_cleaner.simulation.asset_store import R2Credentials
from scripts.asset_store import credential_files, repository_root


class LifecycleClient(Protocol):
    def put_bucket_lifecycle_configuration(
        self,
        *,
        Bucket: str,
        LifecycleConfiguration: dict[str, object],
    ) -> object: ...

    def get_bucket_lifecycle_configuration(
        self, *, Bucket: str
    ) -> dict[str, object]: ...


def lifecycle_configuration() -> dict[str, object]:
    """Expire only digest-addressed dirty-source bundles after one day."""
    return {
        "Rules": [
            {
                "ID": "developer-compute-source-bundles-24h",
                "Status": "Enabled",
                "Filter": {"Prefix": "developer-compute/v1/development-bundles/"},
                "Expiration": {"Days": 1},
                "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 1},
            }
        ]
    }


def apply_lifecycle(client: LifecycleClient, bucket: str) -> dict[str, object]:
    expected = lifecycle_configuration()
    client.put_bucket_lifecycle_configuration(
        Bucket=bucket,
        LifecycleConfiguration=expected,
    )
    actual = client.get_bucket_lifecycle_configuration(Bucket=bucket)
    if actual.get("Rules") != expected["Rules"]:
        raise ValueError("DEVELOPER_COMPUTE_R2_LIFECYCLE_MISMATCH")
    return actual


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    arguments = parser.parse_args()
    root = repository_root()
    config = json.loads(
        (root / "config/assets/r2-development-v1.json").read_text(encoding="utf-8")
    )
    if not arguments.apply:
        print(json.dumps(lifecycle_configuration(), indent=2, sort_keys=True))
        return
    credentials = R2Credentials(_env_file=credential_files(root))
    client = cast(
        LifecycleClient,
        boto3.client(
            "s3",
            endpoint_url=credentials.endpoint_url,
            region_name="auto",
            aws_access_key_id=credentials.access_key_id.get_secret_value(),
            aws_secret_access_key=credentials.secret_access_key.get_secret_value(),
        ),
    )
    apply_lifecycle(client, str(config["bucket"]))
    print("verified developer-compute source-bundle lifecycle")


if __name__ == "__main__":
    main()
