#!/usr/bin/env python3
"""
BACKBLAZE B2 UPLOADER FOR HYBRID CRAWLER
- Downloads images/videos from Facebook CDN
- Uploads them to Backblaze B2 organized by ad_archive_id
- Replaces Facebook URLs with permanent Backblaze B2 URLs
- Uploads the final JSON to Backblaze B2

USAGE:
  python3 b2_uploader.py                           # Upload default hybrid_ads_100.json
  python3 b2_uploader.py --input out/custom.json   # Upload specific file
  python3 b2_uploader.py --skip-media              # Upload JSON only (no image/video download)
  python3 b2_uploader.py --workers 10              # Use 10 concurrent download threads
"""

import os
import sys
import json
import time
import logging
import argparse
import threading
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional, Any, Union
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlparse

import httpx
import boto3
from botocore.config import Config

try:
    from ad_schema import normalize_ad, normalize_ads_batch
except ImportError:
    import importlib.util
    _spec = importlib.util.spec_from_file_location("ad_schema", Path(__file__).parent / "ad_schema.py")
    _mod = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_mod)
    normalize_ad = _mod.normalize_ad
    normalize_ads_batch = _mod.normalize_ads_batch

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

B2_KEY_ID = os.environ.get("B2_APPLICATION_KEY_ID", "").strip()
B2_APP_KEY = os.environ.get("B2_APPLICATION_KEY", "").strip()
B2_BUCKET_NAME = os.environ.get("B2_BUCKET_NAME", "").strip()
B2_ENDPOINT_URL = os.environ.get("B2_ENDPOINT_URL", "").strip()

if B2_ENDPOINT_URL:
    # Remove any extra https:// prefixes that might have been added by strip or env var
    B2_ENDPOINT_URL = B2_ENDPOINT_URL.replace("https://", "").replace("http://", "")
    B2_ENDPOINT_URL = f"https://{B2_ENDPOINT_URL}"
else:
    logger.error("B2_ENDPOINT_URL is not set in environment variables")

OUTPUT_DIR = Path(__file__).parent / "out"


def get_s3_client():
    return boto3.client(
        "s3",
        endpoint_url=B2_ENDPOINT_URL,
        aws_access_key_id=B2_KEY_ID,
        aws_secret_access_key=B2_APP_KEY,
        config=Config(
            signature_version="s3v4",
            retries={"max_attempts": 3, "mode": "standard"},
        ),
    )


def test_connection():
    try:
        s3 = get_s3_client()
        s3.head_bucket(Bucket=B2_BUCKET_NAME)
        logger.info(f"Connected to Backblaze B2 bucket: {B2_BUCKET_NAME}")
        return True
    except Exception as e:
        logger.error(f"Failed to connect to B2: {e}")
        return False


def download_media(url: str, timeout: int = 30) -> Optional[bytes]:
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            resp = client.get(url)
            resp.raise_for_status()
            return resp.content
    except Exception as e:
        logger.warning(f"Failed to download {url[:80]}...: {e}")
        return None


def upload_to_b2(s3_client, data: bytes, key: str, content_type: str = "application/octet-stream") -> Optional[str]:
    try:
        s3_client.put_object(
            Bucket=B2_BUCKET_NAME,
            Key=key,
            Body=data,
            ContentType=content_type,
        )
        public_url = f"{B2_ENDPOINT_URL}/{B2_BUCKET_NAME}/{key}"
        return public_url
    except Exception as e:
        logger.error(f"Failed to upload {key}: {e}")
        return None


def get_extension_from_url(url: str, media_type: str = "image") -> str:
    parsed = urlparse(url)
    path = parsed.path.lower()
    if ".jpg" in path or ".jpeg" in path:
        return ".jpg"
    if ".png" in path:
        return ".png"
    if ".webp" in path:
        return ".webp"
    if ".gif" in path:
        return ".gif"
    if ".mp4" in path:
        return ".mp4"
    if ".mov" in path:
        return ".mov"
    if ".webm" in path:
        return ".webm"
    return ".jpg" if media_type == "image" else ".mp4"


def get_content_type(ext: str) -> str:
    mapping = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".gif": "image/gif",
        ".mp4": "video/mp4",
        ".mov": "video/quicktime",
        ".webm": "video/webm",
    }
    return mapping.get(ext, "application/octet-stream")


stats_lock = threading.Lock()


def process_single_ad(s3_client, ad: dict, stats: dict) -> dict:
    ad = normalize_ad(ad)
    ad_id = ad.get("ad_archive_id", "unknown")
    new_image_urls = []
    new_video_urls = []
    new_profile_pic = ad.get("page_profile_picture_url")
    local_images = 0
    local_videos = 0
    local_bytes = 0
    local_failed = 0

    for i, img_url in enumerate(ad.get("image_urls", [])):
        if not img_url:
            continue
        ext = get_extension_from_url(img_url, "image")
        key = f"ads/{ad_id}/image_{i}{ext}"

        data = download_media(img_url)
        if data:
            b2_url = upload_to_b2(s3_client, data, key, get_content_type(ext))
            if b2_url:
                new_image_urls.append(b2_url)
                local_images += 1
                local_bytes += len(data)
            else:
                new_image_urls.append(img_url)
                local_failed += 1
        else:
            new_image_urls.append(img_url)
            local_failed += 1

    for i, vid_url in enumerate(ad.get("video_urls", [])):
        if not vid_url:
            continue
        ext = get_extension_from_url(vid_url, "video")
        key = f"ads/{ad_id}/video_{i}{ext}"

        data = download_media(vid_url, timeout=60)
        if data:
            b2_url = upload_to_b2(s3_client, data, key, get_content_type(ext))
            if b2_url:
                new_video_urls.append(b2_url)
                local_videos += 1
                local_bytes += len(data)
            else:
                new_video_urls.append(vid_url)
                local_failed += 1
        else:
            new_video_urls.append(vid_url)
            local_failed += 1

    profile_url = ad.get("page_profile_picture_url")
    if profile_url:
        ext = get_extension_from_url(profile_url, "image")
        key = f"ads/{ad_id}/profile{ext}"
        data = download_media(profile_url)
        if data:
            b2_url = upload_to_b2(s3_client, data, key, get_content_type(ext))
            if b2_url:
                new_profile_pic = b2_url
                local_images += 1
                local_bytes += len(data)
            else:
                local_failed += 1
        else:
            local_failed += 1

    ad["image_urls"] = new_image_urls
    ad["video_urls"] = new_video_urls
    ad["page_profile_picture_url"] = new_profile_pic
    ad["b2_uploaded_at"] = datetime.utcnow().isoformat()
    if "raw_snapshot" in ad:
        del ad["raw_snapshot"]
    if "snapshot" in ad:
        del ad["snapshot"]

    with stats_lock:
        stats["ads_processed"] += 1
        stats["images_uploaded"] += local_images
        stats["videos_uploaded"] += local_videos
        stats["bytes_uploaded"] += local_bytes
        stats["failed"] += local_failed

    return ad


def run_upload(input_file: str, skip_media: bool = False, max_workers: int = 5):
    input_path = Path(input_file)
    if not input_path.exists():
        logger.error(f"Input file not found: {input_path}")
        sys.exit(1)

    if not test_connection():
        logger.error("Cannot connect to Backblaze B2. Check your credentials.")
        sys.exit(1)

    logger.info(f"Loading {input_path}...")
    with open(input_path, "r") as f:
        data = json.load(f)

    ads = normalize_ads_batch(data.get("ads", []))
    data["ads"] = ads
    logger.info(f"Found {len(ads)} ads to process (schema normalized)")

    s3 = get_s3_client()

    stats = {
        "ads_processed": 0,
        "images_uploaded": 0,
        "videos_uploaded": 0,
        "bytes_uploaded": 0,
        "failed": 0,
        "start_time": time.time(),
    }

    if not skip_media:
        logger.info(f"Downloading & uploading media with {max_workers} workers...")

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {}
            for i, ad in enumerate(ads):
                future = executor.submit(process_single_ad, s3, ad, stats)
                futures[future] = i

            for future in as_completed(futures):
                idx = futures[future]
                try:
                    ads[idx] = future.result()
                except Exception as e:
                    logger.error(f"Error processing ad #{idx}: {e}")

                if stats["ads_processed"] % 100 == 0 and stats["ads_processed"] > 0:
                    elapsed = time.time() - stats["start_time"]
                    rate = stats["ads_processed"] / elapsed
                    logger.info(
                        f"Progress: {stats['ads_processed']}/{len(ads)} ads "
                        f"| {stats['images_uploaded']} images "
                        f"| {stats['videos_uploaded']} videos "
                        f"| {stats['bytes_uploaded'] / 1024 / 1024:.1f} MB "
                        f"| {rate:.1f} ads/sec"
                    )

    data["ads"] = ads
    data["b2_upload_date"] = datetime.utcnow().isoformat()
    data["b2_bucket"] = B2_BUCKET_NAME

    date_str = datetime.utcnow().strftime("%Y-%m-%d_%H%M%S")
    json_key = f"data/hybrid_ads_{date_str}.json"
    json_bytes = json.dumps(data, indent=2).encode("utf-8")

    logger.info(f"Uploading JSON ({len(json_bytes) / 1024 / 1024:.1f} MB) to B2 as {json_key}...")
    json_url = upload_to_b2(s3, json_bytes, json_key, "application/json")

    local_output = OUTPUT_DIR / f"hybrid_ads_b2_{date_str}.json"
    with open(local_output, "w") as f:
        json.dump(data, f, indent=2)

    elapsed = time.time() - stats["start_time"]

    print("\n" + "=" * 60)
    print("  BACKBLAZE B2 UPLOAD COMPLETE")
    print("=" * 60)
    print(f"  Ads processed:    {stats['ads_processed']}")
    print(f"  Images uploaded:  {stats['images_uploaded']}")
    print(f"  Videos uploaded:  {stats['videos_uploaded']}")
    print(f"  Data uploaded:    {stats['bytes_uploaded'] / 1024 / 1024:.1f} MB")
    print(f"  Failed downloads: {stats['failed']}")
    print(f"  Time elapsed:     {elapsed:.0f}s")
    print(f"  JSON uploaded to: {json_url}")
    print(f"  Local copy:       {local_output}")
    print("=" * 60 + "\n")

    # After successful upload, move the input file to an 'uploaded' archive
    archive_dir = input_path.parent / "uploaded"
    archive_dir.mkdir(exist_ok=True)
    
    # Rename with timestamp to avoid collisions
    archive_name = f"{input_path.stem}_{datetime.now().strftime('%Y%m%d_%H%M%S')}{input_path.suffix}"
    try:
        input_path.rename(archive_dir / archive_name)
        logger.info(f"Archived input file to {archive_dir / archive_name}")
        
        # Cleanup old archives (keep only past 3 days)
        now = time.time()
        for old_file in archive_dir.glob("*.json"):
            if now - old_file.stat().st_mtime > 3 * 24 * 3600:
                old_file.unlink()
                logger.info(f"Deleted old archive: {old_file.name}")
    except Exception as e:
        logger.error(f"Failed to archive/cleanup input file: {e}")

    return json_url


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Upload crawler data to Backblaze B2")
    parser.add_argument(
        "--input", "-i",
        default=str(OUTPUT_DIR / "hybrid_ads_100.json"),
        help="Path to the JSON file from the crawler",
    )
    parser.add_argument(
        "--skip-media",
        action="store_true",
        help="Skip downloading images/videos, only upload JSON",
    )
    parser.add_argument(
        "--workers", "-w",
        type=int,
        default=50,
        help="Concurrent download/upload threads (default: 50 for high-speed VMs)",
    )

    args = parser.parse_args()
    run_upload(args.input, args.skip_media, args.workers)
