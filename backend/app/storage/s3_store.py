"""Placeholder S3/MinIO storage adapter interface."""

from typing import BinaryIO


class S3Store:
    def __init__(self, endpoint: str, bucket: str, access_key: str, secret_key: str) -> None:
        self.endpoint = endpoint
        self.bucket = bucket
        self.access_key = access_key
        self.secret_key = secret_key
        # In a real implementation, configure a boto3 client here.

    def save(self, file_obj: BinaryIO, filename: str, assessment_id: str):
        raise NotImplementedError("S3 adapter not implemented in MVP")

