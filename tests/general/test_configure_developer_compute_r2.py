from __future__ import annotations

from scripts.configure_developer_compute_r2 import (
    apply_lifecycle,
    lifecycle_configuration,
)


class FakeLifecycleClient:
    def __init__(self) -> None:
        self.configuration: dict[str, object] = {}

    def put_bucket_lifecycle_configuration(
        self,
        *,
        Bucket: str,
        LifecycleConfiguration: dict[str, object],
    ) -> None:
        assert Bucket == "bucket"
        self.configuration = LifecycleConfiguration

    def get_bucket_lifecycle_configuration(self, *, Bucket: str) -> dict[str, object]:
        assert Bucket == "bucket"
        return self.configuration


def test_r2_bundle_lifecycle_expires_only_source_bundle_prefix_after_one_day() -> None:
    configuration = lifecycle_configuration()
    rule = configuration["Rules"][0]  # type: ignore[index]

    assert rule["Filter"] == {  # type: ignore[index]
        "Prefix": "developer-compute/v1/development-bundles/"
    }
    assert rule["Expiration"] == {"Days": 1}  # type: ignore[index]


def test_r2_lifecycle_is_read_back_after_application() -> None:
    client = FakeLifecycleClient()

    actual = apply_lifecycle(client, "bucket")

    assert actual == lifecycle_configuration()
