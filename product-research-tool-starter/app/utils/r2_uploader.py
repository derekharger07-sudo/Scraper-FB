import os
import boto3
import requests
from pathlib import Path
from typing import Optional
import tempfile
import mimetypes
from urllib.parse import urlparse
import logging

logger = logging.getLogger(__name__)

class CloudflareR2Uploader:
    def __init__(self):
        self.account_id = os.getenv('R2_ACCOUNT_ID')
        self.access_key_id = os.getenv('R2_ACCESS_KEY_ID')
        self.secret_access_key = os.getenv('R2_SECRET_ACCESS_KEY')
        self.bucket_name = os.getenv('R2_BUCKET_NAME', 'fb-ad-media')
        self.public_url_base = os.getenv('R2_PUBLIC_URL')
        
        if not all([self.account_id, self.access_key_id, self.secret_access_key]):
            logger.warning("R2 credentials not configured. Media upload disabled.")
            self.enabled = False
            self.s3_client = None
        else:
            self.enabled = True
            self.s3_client = boto3.client(
                's3',
                endpoint_url=f'https://{self.account_id}.r2.cloudflarestorage.com',
                aws_access_key_id=self.access_key_id,
                aws_secret_access_key=self.secret_access_key,
                region_name='auto'
            )
            logger.info(f"R2 uploader initialized. Bucket: {self.bucket_name}")
    
    def download_media(self, url: str):
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            
            content = response.content
            content_type = response.headers.get('content-type', 'application/octet-stream').lower()
            
            if 'image' in content_type:
                if 'jpeg' in content_type or 'jpg' in content_type:
                    extension = '.jpg'
                elif 'png' in content_type:
                    extension = '.png'
                elif 'webp' in content_type:
                    extension = '.webp'
                elif 'gif' in content_type:
                    extension = '.gif'
                else:
                    extension = '.jpg'
            elif 'video' in content_type:
                if 'mp4' in content_type:
                    extension = '.mp4'
                elif 'webm' in content_type:
                    extension = '.webm'
                elif 'quicktime' in content_type:
                    extension = '.mov'
                else:
                    extension = '.mp4'
            else:
                parsed_url = urlparse(url)
                url_path = parsed_url.path
                url_ext = os.path.splitext(url_path)[1].lower()
                if url_ext in ['.jpg', '.jpeg', '.png', '.webp', '.gif', '.mp4', '.webm', '.mov']:
                    extension = url_ext if url_ext != '.jpeg' else '.jpg'
                else:
                    extension = '.jpg'
            
            return content, extension
            
        except Exception as e:
            logger.error(f"Failed to download media from {url}: {e}")
            return None
    
    def upload_to_r2(self, content: bytes, file_name: str, content_type: Optional[str] = None) -> Optional[str]:
        if not self.enabled or not self.s3_client:
            logger.debug("R2 upload skipped (not configured)")
            return None
        
        try:
            if content_type is None:
                content_type = mimetypes.guess_type(file_name)[0] or 'application/octet-stream'
            
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=file_name,
                Body=content,
                ContentType=content_type
            )
            
            if self.public_url_base:
                public_url = f"{self.public_url_base.rstrip('/')}/{file_name}"
            else:
                public_url = f"https://{self.bucket_name}.{self.account_id}.r2.cloudflarestorage.com/{file_name}"
            
            logger.info(f"Uploaded to R2: {file_name} ({len(content)} bytes)")
            return public_url
            
        except Exception as e:
            logger.error(f"Failed to upload to R2: {e}")
            return None
    
    def download_and_upload(self, facebook_url: str, ad_id: str, media_type: str = 'image', index: int = 0) -> Optional[str]:
        if not self.enabled:
            return facebook_url
        
        result = self.download_media(facebook_url)
        if not result:
            logger.warning(f"Could not download media for ad {ad_id}")
            return facebook_url
        
        content, extension = result
        
        file_name = f"ads/{ad_id}/{media_type}_{index}{extension}"
        
        r2_url = self.upload_to_r2(content, file_name)
        
        if r2_url:
            logger.info(f"✓ Replaced Facebook URL with R2: {file_name}")
            return r2_url
        else:
            logger.warning(f"Upload failed, keeping original URL for ad {ad_id}")
            return facebook_url
    
    def process_ad_media(self, ad_data: dict) -> dict:
        if not self.enabled:
            logger.debug("R2 disabled, returning original ad data")
            return ad_data
        
        ad_id = ad_data.get('external_id', 'unknown')
        
        if ad_data.get('image_url'):
            original_url = ad_data['image_url']
            if 'fbcdn.net' in original_url or 'facebook.com' in original_url:
                logger.info(f"Processing image for ad {ad_id}")
                ad_data['image_url'] = self.download_and_upload(
                    original_url, 
                    ad_id, 
                    media_type='image',
                    index=0
                )
        
        if ad_data.get('video_url'):
            original_url = ad_data['video_url']
            if 'fbcdn.net' in original_url or 'facebook.com' in original_url:
                logger.info(f"Processing video for ad {ad_id}")
                ad_data['video_url'] = self.download_and_upload(
                    original_url,
                    ad_id,
                    media_type='video',
                    index=0
                )
        
        if ad_data.get('advertiser_favicon'):
            original_url = ad_data['advertiser_favicon']
            if 'fbcdn.net' in original_url or 'scontent' in original_url:
                logger.info(f"Processing favicon for ad {ad_id}")
                ad_data['advertiser_favicon'] = self.download_and_upload(
                    original_url,
                    ad_id,
                    media_type='favicon',
                    index=0
                )
        
        return ad_data


r2_uploader = CloudflareR2Uploader()
