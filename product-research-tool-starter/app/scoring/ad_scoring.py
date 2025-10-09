import re
from typing import Dict

def score_ad(ad: Dict) -> Dict:
    """
    Takes a single ad dict and returns it with scoring fields added.
    """
    demand_score = 0
    comp_score = 0
    angle_score = 0
    geo_score = 0

    # --- Demand
    caption = ad.get("caption") or ""
    if ad.get("video_url"):
        demand_score += 15  # video ads perform better
    if len(caption) > 50:
        demand_score += 10
    if "free" in caption.lower() or "sale" in caption.lower():
        demand_score += 5

    # --- Competition
    advertiser = ad.get("advertiser_name") or ""
    if re.search(r"(amazon|walmart|nike|shein)", advertiser.lower()):
        comp_score = 5
    else:
        comp_score = 15

    # --- Angle uniqueness
    if "before/after" in caption.lower() or "testimonial" in caption.lower():
        angle_score = 10
    else:
        angle_score = 20
    if len(caption.split()) > 20:
        angle_score += 5

    # --- Geo Potential
    country = ad.get("country")
    if country and country not in ["US", "CA", "UK", "AU"]:
        geo_score = 20  # underserved geo
    else:
        geo_score = 10

    # --- Final total
    total = demand_score + comp_score + angle_score + geo_score

    ad["demand_score"] = demand_score
    ad["competition_score"] = comp_score
    ad["angle_score"] = angle_score
    ad["geo_score"] = geo_score
    ad["total_score"] = total

    return ad
