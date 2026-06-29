from minio import Minio
import uuid
import tempfile
import os
from datetime import timedelta

from backend.app.utils.config.minio import (
    MINIO_ENDPOINT,
    MINIO_ACCESS_KEY,
    MINIO_SECRET_KEY,
    MINIO_BUCKET
)

client = Minio(
    MINIO_ENDPOINT,
    access_key=MINIO_ACCESS_KEY,
    secret_key=MINIO_SECRET_KEY,
    secure=False
)

def ensure_bucket(): 
    if not client.bucket_exists(MINIO_BUCKET): 
        client.make_bucket(MINIO_BUCKET)


def upload_file(file, user):
    ensure_bucket()

    object_name = f"{user['user_id']}/{uuid.uuid4()}_{file.filename}"

    client.put_object(
        bucket_name=MINIO_BUCKET,
        object_name=object_name,
        data=file.file,
        length=-1,
        part_size=10 * 1024 * 1024,
        content_type=file.content_type
    )

    return object_name

def get_presigned_url(object_name: str) -> str:
    """Return a public URL for the object."""
    # Return direct URL since we set the bucket to public-read
    return f"http://localhost:9000/{MINIO_BUCKET}/{object_name}"

def delete_file(object_name: str):
    """Delete a file from MinIO."""
    try:
        client.remove_object(MINIO_BUCKET, object_name)
    except Exception as e:
        print(f"Error deleting file from minio: {e}")

def download_to_tempfile(object_name: str) -> str:
    """Download a file from MinIO to a temporary file and return its path."""
    try:
        # Create a temp file that won't be auto-deleted immediately
        fd, temp_path = tempfile.mkstemp(suffix=".pdf")
        os.close(fd)
        
        client.fget_object(MINIO_BUCKET, object_name, temp_path)
        return temp_path
    except Exception as e:
        print(f"Error downloading file from minio: {e}")
        return ""