#!/usr/bin/env python3
"""
UNIFIED AD SCHEMA - Single source of truth for all pipeline components.

Every ad object flowing through Crawler → Enricher → B2 Uploader → Frontend
uses these exact field names. Frontend developers should reference this file
for the canonical API contract.

PIPELINE FLOW:
  Step 1: Hybrid Crawler   → fills CRAWLER_FIELDS
  Step 2: Landing Enricher  → fills ENRICHMENT_FIELDS + SCORING_FIELDS
  Step 3: B2 Uploader       → fills MEDIA_FIELDS (replaces temp URLs with permanent B2 URLs)
"""

from typing import Dict, Any, Optional, List

SCHEMA_VERSION = "2.0"

AD_SCHEMA: Dict[str, Any] = {
    "ad_archive_id":            None,
    "page_name":                None,
    "page_id":                  None,
    "page_profile_picture_url": None,
    "start_date":               None,
    "is_active":                None,
    "body_text":                "",
    "cta_text":                 "",
    "link_url":                 "",
    "link_title":               "",
    "link_description":         "",
    "image_urls":               [],
    "video_urls":               [],
    "collation_count":          1,
    "product_name":             None,
    "product_price":            None,
    "platform_type":            None,
    "page_type":                None,
    "is_cj_dropshipping":       False,
    "is_dsers":                 False,
    "is_printful":              False,
    "is_printify":              False,
    "total_score":              0,
    "stars":                    1,
    "days_running":             0,
    "monthly_visits":           0,
    "enrichment_error":         None,
    "enriched_at":              None,
    "b2_uploaded_at":           None,
}

FIELD_ALIASES = {
    "ad_id":    "ad_archive_id",
    "images":   "image_urls",
    "videos":   "video_urls",
}


def normalize_ad(ad: Dict[str, Any]) -> Dict[str, Any]:
    for old_key, new_key in FIELD_ALIASES.items():
        if old_key in ad and new_key not in ad:
            ad[new_key] = ad.pop(old_key)
        elif old_key in ad and new_key in ad:
            ad.pop(old_key)

    normalized = {}
    for key, default in AD_SCHEMA.items():
        if key in ad:
            val = ad[key]
            if isinstance(default, list) and not isinstance(val, list):
                val = [val] if val else []
            normalized[key] = val
        else:
            if isinstance(default, list):
                normalized[key] = list(default)
            else:
                normalized[key] = default

    for key, val in ad.items():
        if key not in normalized and key != "raw_snapshot" and key != "snapshot":
            normalized[key] = val

    return normalized


def normalize_ads_batch(ads: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [normalize_ad(ad) for ad in ads]


FRONTEND_REFERENCE = """
============================================================
  FRONTEND FIELD REFERENCE - Copy/paste for your components
============================================================

CARD HEADER:
  ad.ad_archive_id        → string   | Unique ad identifier (e.g. "123456789")
  ad.page_name            → string   | Advertiser name (e.g. "Cool Gadgets Store")
  ad.page_id              → string   | Facebook page ID of the advertiser
  ad.page_profile_picture_url → string | Advertiser avatar (permanent B2 URL)
  ad.stars                → int 1-5  | Star rating for opportunity quality
  ad.total_score          → int 0-100| Raw numerical score

PRODUCT INFO:
  ad.product_name         → string   | Extracted product name (e.g. "The Glow Lamp")
  ad.product_price        → string   | Price with currency (e.g. "$29.99", "€19.00")
  ad.platform_type        → string   | "shopify" | "woocommerce" | "wix" | "squarespace"
                                     | "bigcommerce" | "wordpress" | "magento"
                                     | "prestashop" | "webflow" | "custom" | "unknown"
  ad.page_type            → string   | "product_page" | "survey_page" | "advertorial"

AD CONTENT:
  ad.body_text            → string   | Full ad copy text
  ad.cta_text             → string   | Call-to-action button text (e.g. "Shop Now")
  ad.link_url             → string   | Landing page destination URL
  ad.link_title           → string   | Ad headline/title
  ad.link_description     → string   | Ad description text

MEDIA (permanent B2 URLs after upload):
  ad.image_urls           → string[] | List of ad creative image URLs
  ad.video_urls           → string[] | List of ad creative video URLs

PERFORMANCE METRICS:
  ad.days_running         → int      | How many days this ad has been active
  ad.collation_count      → int      | Number of duplicate creatives found
  ad.monthly_visits       → int      | Estimated monthly traffic to landing page
  ad.is_active            → bool     | Whether the ad is currently running
  ad.start_date           → int      | Unix timestamp of when ad started

SUPPLIER DETECTION:
  ad.is_cj_dropshipping   → bool     | CJ Dropshipping supplier detected
  ad.is_dsers             → bool     | DSers/AliExpress integration detected
  ad.is_printful          → bool     | Printful print-on-demand detected
  ad.is_printify          → bool     | Printify print-on-demand detected

PIPELINE METADATA:
  ad.enrichment_error     → string?  | Error message if enrichment failed (null = success)
  ad.enriched_at          → string?  | ISO timestamp when enrichment completed
  ad.b2_uploaded_at       → string?  | ISO timestamp when B2 upload completed
============================================================
"""

if __name__ == "__main__":
    print(FRONTEND_REFERENCE)
