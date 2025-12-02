import sys, os
from fastapi import FastAPI, Query, BackgroundTasks, Request, HTTPException, Depends, Cookie, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from typing import List, Optional
from sqlmodel import select, desc
from sqlalchemy import or_, String, cast
from app.db.repo import get_session, init_db
from app.db.models import OpportunityCard, AdCreative, User
from fastapi.middleware.cors import CORSMiddleware
from fastapi.encoders import jsonable_encoder

# 🧠 Import the analyzer
from app.api.analyze_ad import analyze_video

# 🔐 Import authentication utilities
from app.api.auth import (
    create_user,
    authenticate_user,
    get_user_by_username,
    get_user_by_email,
    get_user_by_id,
    create_session_token,
    verify_session_token
)

# 📊 Import keyword trends service
from app.workers.spyfu_keyword_trends import get_keyword_trends

# 📊 Import SearchAPI Google Trends service
from app.workers.searchapi_trends import (
    get_google_trends_timeseries,
    get_google_trends_geo_map,
    get_google_trends_related_queries,
    get_google_trends_related_topics
)

# 📊 Import DataForSEO Google Trends service (5-year data + hourly)
from app.workers.dataforseo_trends import (
    get_dataforseo_trends_custom,
    get_dataforseo_trends_hourly
)

# 📊 Import PyTrends service (free Google Trends API)
from app.workers.pytrends_wrapper import (
    get_pytrends_interest_over_time,
    get_pytrends_interest_by_region,
    get_pytrends_related_queries
)

# Add project root to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

app = FastAPI(title="Product Research Tool — Thin Slice API")

FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:3000")
allowed_origins = [
    FRONTEND_URL,
    "https://b753f92c-5510-4537-9c61-358b6d74bdf3-00-390tl0pzcht9z.riker.replit.dev",
    "*"  # Allow all origins for development
]
if os.environ.get("REPLIT_DEV_DOMAIN"):
    allowed_origins.append(f"https://{os.environ['REPLIT_DEV_DOMAIN']}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


async def get_current_user(session_token: Optional[str] = Cookie(None)) -> Optional[User]:
    if not session_token:
        return None
    user_id = verify_session_token(session_token)
    if not user_id:
        return None
    return get_user_by_id(user_id)


async def require_auth(current_user: Optional[User] = Depends(get_current_user)) -> User:
    if not current_user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return current_user


class SignupRequest(BaseModel):
    username: str
    email: str
    password: str


class LoginRequest(BaseModel):
    username: str
    password: str


@app.post("/api/signup")
async def signup(request: SignupRequest, response: Response):
    if get_user_by_username(request.username):
        raise HTTPException(status_code=400, detail="Username already exists")
    if get_user_by_email(request.email):
        raise HTTPException(status_code=400, detail="Email already exists")
    
    user = create_user(request.username, request.email, request.password)
    
    if not user.id:
        raise HTTPException(status_code=500, detail="Failed to create user")
    
    token = create_session_token(user.id)
    is_production = os.environ.get("REPLIT_DEPLOYMENT") == "1"
    response.set_cookie(
        key="session_token",
        value=token,
        httponly=True,
        secure=is_production,
        samesite="lax",
        max_age=86400 * 7
    )
    
    return {
        "success": True,
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email
        }
    }


@app.post("/api/login")
async def login(request: LoginRequest, response: Response):
    user = authenticate_user(request.username, request.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    
    if not user.id:
        raise HTTPException(status_code=500, detail="Invalid user data")
    
    token = create_session_token(user.id)
    is_production = os.environ.get("REPLIT_DEPLOYMENT") == "1"
    response.set_cookie(
        key="session_token",
        value=token,
        httponly=True,
        secure=is_production,
        samesite="lax",
        max_age=86400 * 7
    )
    
    return {
        "success": True,
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email
        }
    }


@app.post("/api/logout")
async def logout(response: Response):
    is_production = os.environ.get("REPLIT_DEPLOYMENT") == "1"
    response.delete_cookie(
        key="session_token",
        path="/",
        samesite="lax",
        secure=is_production
    )
    return {"success": True}


@app.get("/api/user")
async def get_user(current_user: Optional[User] = Depends(get_current_user)):
    if not current_user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email
    }


# Scraper endpoint
@app.post("/scrape")
async def run_scraper(background_tasks: BackgroundTasks):
    def run_scrape():
        from run_test_scraper import main as run_test_scraper
        run_test_scraper()
    background_tasks.add_task(run_scrape)
    return {"status": "Scraper started 🚀"}


class AnalyzeRequest(BaseModel):
    video_url: str
    ad_text: Optional[str] = ""


@app.post("/analyze")
async def analyze_ad(request: AnalyzeRequest):
    """
    Analyze a video ad using GPT-5 AI.
    Returns creative insights: emotions, scenes, product focus, and structure.
    """
    try:
        # Validate video URL is provided
        if not request.video_url or request.video_url.strip() == "":
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "error": "Missing video URL",
                    "message": "This ad doesn't have a video to analyze. Video URL is required."
                }
            )
        
        analysis = analyze_video(request.video_url, request.ad_text)
        return {
            "success": True,
            "analysis": analysis
        }
    except ValueError as e:
        # Handle missing API key or invalid input
        error_msg = str(e)
        if "OPENAI_API_KEY" in error_msg:
            message = "OpenAI API key not configured"
        elif "Video URL" in error_msg:
            message = "This ad doesn't have a video to analyze"
        else:
            message = error_msg
        
        return JSONResponse(
            status_code=400,
            content={
                "success": False,
                "error": str(e),
                "message": message
            }
        )
    except Exception as e:
        # Handle other errors (network, video download, etc.)
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": str(e),
                "message": "Analysis failed - unable to process video"
            }
        )


class OpportunityCardOut(BaseModel):
    product_hash: str
    score: float
    price_band: str | None = None
    recommended_geos: List[str] | None = None
    reasons: List[str] | None = None


class AdCreativeOut(BaseModel):
    id: int
    account_name: Optional[str]
    advertiser_favicon: Optional[str]
    caption: Optional[str]
    landing_url: Optional[str]
    video_url: Optional[str]
    country: Optional[str]
    started_running_on: Optional[str]
    days_running: Optional[int]
    total_score: Optional[int]
    stars: Optional[int]
    creative_variant_count: Optional[int]
    creative_hash: Optional[str]
    monthly_visits: Optional[int]
    is_spark_ad: Optional[bool]
    advertiser_total_ads: Optional[int] = None  # Total ads count for this advertiser
    platform_type: Optional[str]
    product_name: Optional[str]
    product_price: Optional[str]
    page_type: Optional[str]
    ad_image: Optional[str] = None  # Ad creative image from raw JSON
    poster_url: Optional[str] = None  # Video poster/thumbnail from raw JSON
    is_active: Optional[bool]
    fb_delivery_status: Optional[str]
    detection_method: Optional[str]
    page_id: Optional[str]
    raw: Optional[dict]


def to_out(card: OpportunityCard) -> OpportunityCardOut:
    return OpportunityCardOut(
        product_hash=card.product_hash,
        score=card.score,
        price_band=card.price_band,
        recommended_geos=card.recommended_geos.split(",") if card.recommended_geos else None,
        reasons=card.reasons.split("\n") if card.reasons else None,
    )


@app.on_event("startup")
def _startup():
    init_db()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/keyword-trends")
async def keyword_trends(
    keyword: str = Query(..., description="Keyword to analyze"),
    country: str = Query("US", description="Country code (default: US)")
):
    """
    📊 Keyword Trends Dashboard
    
    Get 12-month SEO & PPC trend data for a specific keyword
    
    Returns:
        - monthlyData: 12 months of search volume, difficulty, and CPC trends
        - currentMetrics: Latest keyword metrics (search volume, difficulty, click share, top result)
    
    Example: GET /api/keyword-trends?keyword=fleece%20leggings&country=US
    """
    try:
        trends_data = get_keyword_trends(keyword, country)
        
        if not trends_data:
            raise HTTPException(
                status_code=404,
                detail=f"Unable to fetch keyword data for '{keyword}'. Check SpyFu API configuration."
            )
        
        return trends_data
        
    except HTTPException:
        # Re-raise HTTP exceptions (like 404) without converted to 500
        raise
    except Exception as e:
        # Log the error for debugging
        import logging
        logging.error(f"Error fetching keyword trends for '{keyword}': {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error fetching keyword trends: {str(e)}"
        )


@app.get("/api/keyword-search-volume")
async def keyword_search_volume(
    keyword: str = Query(..., description="Keyword to analyze"),
    months: int = Query(12, description="Number of months to retrieve (default: 12)"),
    geo: str = Query("US", description="Country code (default: US)")
):
    """
    📊 Google Trends Search Volume
    
    Get search volume data for a specific keyword over time using Google Trends
    
    Returns:
        - data: Array of monthly search volume data points
        - keyword: The searched keyword
        - timeseries: Raw timeseries data from Google Trends
    
    Example: GET /api/keyword-search-volume?keyword=dog&months=12&geo=US
    """
    try:
        # Fetch Google Trends data using SearchAPI
        trends_data = get_google_trends_timeseries(keyword, geo=geo, time_range="today 12-m")
        
        if trends_data.get("status") != "success":
            raise HTTPException(
                status_code=404,
                detail=f"Unable to fetch search volume data for '{keyword}'"
            )
        
        timeseries = trends_data.get("timeseries", [])
        
        # Convert timeseries data to monthly format
        from datetime import datetime
        from collections import defaultdict
        
        monthly_data = defaultdict(list)
        
        for point in timeseries:
            try:
                # Parse date from SearchAPI format
                date_str = point.get("date", "")
                if date_str:
                    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
                    month_key = date_obj.strftime("%B %Y")
                    value = point.get("value", 0)
                    monthly_data[month_key].append(int(value) if value else 0)
            except:
                pass
        
        # Convert to list format
        data_points = []
        for month in sorted(monthly_data.keys(), key=lambda x: datetime.strptime(x, "%B %Y")):
            avg_interest = sum(monthly_data[month]) / len(monthly_data[month]) if monthly_data[month] else 0
            data_points.append({
                "month": month,
                "search_volume": int(avg_interest)
            })
        
        # Limit to requested months
        data_points = data_points[-months:] if len(data_points) > months else data_points
        
        return {
            "data": data_points,
            "keyword": keyword,
            "geo": geo,
            "timeseries": timeseries,
            "total_data_points": len(data_points)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        import logging
        logging.error(f"Error fetching search volume for '{keyword}': {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error fetching search volume: {str(e)}"
        )


@app.get("/api/keyword-search-volume-daily")
async def keyword_search_volume_daily(
    keyword: str = Query(..., description="Keyword to analyze"),
    geo: str = Query("US", description="Country code (default: US)")
):
    """
    📊 Google Trends Search Volume - Daily Breakdown
    
    Get daily search volume data for a specific keyword using SearchAPI
    
    Returns:
        - timeseries: Daily data points with dates and values
        - keyword: The searched keyword
        - geo: Geographic region
    
    Example: GET /api/keyword-search-volume-daily?keyword=dog&geo=US
    """
    try:
        # Fetch Google Trends data using SearchAPI
        trends_data = get_google_trends_timeseries(keyword, geo=geo, time_range="today 12-m")
        
        if trends_data.get("status") != "success":
            raise HTTPException(
                status_code=404,
                detail=f"Unable to fetch search volume data for '{keyword}'"
            )
        
        timeseries = trends_data.get("timeseries", [])
        
        return {
            "keyword": keyword,
            "geo": geo,
            "timeseries": timeseries,
            "total_data_points": len(timeseries),
            "note": "Data from SearchAPI Google Trends with daily granularity"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        import logging
        logging.error(f"Error fetching daily search volume for '{keyword}': {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error fetching search volume: {str(e)}"
        )


@app.get("/opportunities", response_model=List[OpportunityCardOut])
def get_opportunities():
    with get_session() as s:
        rows = s.exec(select(OpportunityCard).order_by(desc(OpportunityCard.score))).all()
        return [to_out(r) for r in rows]


@app.get("/ads", response_model=List[AdCreativeOut])
def get_ads(
    search_query: Optional[str] = Query(None),
    country: Optional[str] = Query(None),
    min_score: Optional[int] = Query(None),
    is_active: Optional[bool] = Query(
        None,
        description="Filter by active status (true/false). If not provided, returns both active and inactive ads.",
    ),
    limit: int = 20,
    offset: int = 0,
):
    with get_session() as s:
        stmt = select(AdCreative)
        if search_query:
            like_pattern = f"%{search_query}%"
            stmt = stmt.where(
                or_(
                    AdCreative.search_query.ilike(like_pattern),
                    AdCreative.account_name.ilike(like_pattern),
                    AdCreative.caption.ilike(like_pattern),
                    cast(AdCreative.raw, String).ilike(like_pattern),
                )
            )
        if country:
            stmt = stmt.where(AdCreative.country == country)
        if min_score is not None:
            stmt = stmt.where((AdCreative.total_score != None) & (AdCreative.total_score >= min_score))
        if is_active is not None:
            stmt = stmt.where(AdCreative.is_active == is_active)
        stmt = stmt.order_by(desc(AdCreative.total_score)).offset(offset).limit(limit)
        rows = s.exec(stmt).all()
        
        # Get advertiser total counts for all advertisers in this batch
        advertiser_names = list(set([row.account_name for row in rows if row.account_name]))
        advertiser_counts = {}
        
        if advertiser_names:
            # Count ads per advertiser in one query
            from sqlalchemy import func
            count_stmt = (
                select(AdCreative.account_name, func.count(AdCreative.id).label("total"))
                .where(AdCreative.account_name.in_(advertiser_names))
                .group_by(AdCreative.account_name)
            )
            count_results = s.exec(count_stmt).all()
            advertiser_counts = {name: count for name, count in count_results}
        
        # Add advertiser_total_ads and creative media from raw JSON to each ad
        result = []
        for row in rows:
            ad_dict = jsonable_encoder(row)
            ad_dict["advertiser_total_ads"] = advertiser_counts.get(row.account_name, 1)
            
            # Extract ad_image and poster_url from raw JSON if available
            if row.raw and isinstance(row.raw, dict):
                ad_dict["ad_image"] = row.raw.get("ad_image")
                ad_dict["poster_url"] = row.raw.get("poster_url")
            
            result.append(ad_dict)
        
        return result


# 🧠 ---------------------------------------------------------
# 🧠  AI Analyzer Route
# ------------------------------------------------------------
@app.post("/api/analyze_ad")
async def analyze_ad(request: Request):
    """
    Runs the AI analyzer on a given ad.
    Expects: {"video_url": "...", "ad_text": "..."}
    """
    data = await request.json()
    video_url = data.get("video_url")
    ad_text = data.get("ad_text", "")

    if not video_url:
        return JSONResponse({"error": "Missing video_url"}, status_code=400)

    try:
        result = analyze_video(video_url, ad_text)
        return JSONResponse({"analysis": result})
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


# 📈 ---------------------------------------------------------
# 📈  Google Trends (SearchAPI) Routes
# ---------------------------------------------------------

@app.get("/api/google-trends/timeseries")
async def google_trends_timeseries(
    keyword: str = Query(..., description="Keyword(s) to analyze (comma-separated for multiple)"),
    geo: str = Query("US", description="Country code (default: US)"),
    time_range: str = Query("today 12-m", description="Time period (default: today 12-m = 12 months)"),
    category: int = Query(0, description="Category ID (default: 0 = all categories)")
):
    """📊 Google Trends - Interest Over Time"""
    try:
        result = get_google_trends_timeseries(keyword, geo, time_range, category)
        if result.get("status") != "success":
            raise HTTPException(status_code=404, detail=result.get("error", "Unable to fetch timeseries data"))
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@app.get("/api/google-trends/geo-map")
async def google_trends_geo_map(
    keyword: str = Query(..., description="Keyword to analyze"),
    geo: str = Query("US", description="Country code (default: US)"),
    region: Optional[str] = Query(None, description="Optional: Specific region to drill down")
):
    """📊 Google Trends - Interest by Region"""
    try:
        result = get_google_trends_geo_map(keyword, geo, region)
        if result.get("status") != "success":
            raise HTTPException(status_code=404, detail=result.get("error", "Unable to fetch geographic data"))
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@app.get("/api/google-trends/related-queries")
async def google_trends_related_queries(
    keyword: str = Query(..., description="Keyword to analyze"),
    geo: str = Query("US", description="Country code (default: US)")
):
    """📊 Google Trends - Related Queries"""
    try:
        result = get_google_trends_related_queries(keyword, geo)
        if result.get("status") != "success":
            raise HTTPException(status_code=404, detail=result.get("error", "Unable to fetch related queries"))
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@app.get("/api/google-trends/related-topics")
async def google_trends_related_topics(
    keyword: str = Query(..., description="Keyword to analyze"),
    geo: str = Query("US", description="Country code (default: US)")
):
    """📊 Google Trends - Related Topics"""
    try:
        result = get_google_trends_related_topics(keyword, geo)
        if result.get("status") != "success":
            raise HTTPException(status_code=404, detail=result.get("error", "Unable to fetch related topics"))
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


# 📊 ---------------------------------------------------------
# 📊  DataForSEO Google Trends Routes (5-year data)
# ---------------------------------------------------------

@app.get("/api/dataforseo/google-trends/hourly-7days")
async def dataforseo_trends_hourly_7days(
    keyword: str = Query(..., description="Keyword to analyze"),
    location: str = Query("United States", description="Location (default: United States)"),
    data_type: str = Query("web", description="Data type: web, news, images, youtube, froogle")
):
    """📊 DataForSEO - Hourly Google Trends Data (Last 7 Days, ~53 hourly points)"""
    try:
        result = get_dataforseo_trends_hourly(keyword, location, data_type)
        if result.get("status") != "success":
            raise HTTPException(status_code=404, detail=result.get("error", "Unable to fetch hourly trends"))
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@app.get("/api/dataforseo/google-trends/5year")
async def dataforseo_trends_5year(
    keyword: str = Query(..., description="Keyword to analyze"),
    location: str = Query("United States", description="Location (default: United States)"),
    data_type: str = Query("web", description="Data type: web, news, images, youtube, froogle")
):
    """📊 DataForSEO - 5 Years of Google Trends Data (262 weekly points)"""
    try:
        from datetime import datetime, timedelta
        end_date = datetime.now()
        start_date = end_date - timedelta(days=365*5)
        date_from = start_date.strftime("%Y-%m-%d")
        date_to = end_date.strftime("%Y-%m-%d")
        
        result = get_dataforseo_trends_custom(keyword, date_from, date_to, location, data_type)
        if result.get("status") != "success":
            raise HTTPException(status_code=404, detail=result.get("error", "Unable to fetch 5-year trends"))
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@app.get("/api/dataforseo/google-trends/custom")
async def dataforseo_trends_custom(
    keyword: str = Query(..., description="Keyword to analyze"),
    date_from: str = Query(..., description="Start date (YYYY-MM-DD format)"),
    date_to: str = Query(..., description="End date (YYYY-MM-DD format)"),
    location: str = Query("United States", description="Location (default: United States)"),
    data_type: str = Query("web", description="Data type: web, news, images, youtube, froogle")
):
    """📊 DataForSEO - Custom Date Range Google Trends Data"""
    try:
        result = get_dataforseo_trends_custom(keyword, date_from, date_to, location, data_type)
        if result.get("status") != "success":
            raise HTTPException(status_code=404, detail=result.get("error", "Unable to fetch trend data"))
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


# 📊 ---------------------------------------------------------
# 📊  PyTrends Routes (FREE - No Auth Required)
# ---------------------------------------------------------

@app.get("/api/pytrends/interest-over-time")
async def pytrends_interest_over_time(
    keyword: str = Query(..., description="Keyword to analyze"),
    timeframe: str = Query("today 12-m", description="Time period: today 12-m, today 3-m, now 7-d, etc."),
    location: str = Query("US", description="Location code (US, GB, CA, AU, DE, FR, IN, JP)")
):
    """📊 PyTrends - Interest Over Time (Free, Weekly Data, ~53 points for 12-m)"""
    try:
        result = get_pytrends_interest_over_time(keyword, timeframe, location)
        if result.get("status") != "success":
            raise HTTPException(status_code=404, detail=result.get("error", "Unable to fetch PyTrends data"))
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@app.get("/api/pytrends/interest-by-region")
async def pytrends_interest_by_region(
    keyword: str = Query(..., description="Keyword to analyze"),
    resolution: str = Query("COUNTRY", description="COUNTRY for countries, REGION for US states"),
    location: str = Query("US", description="Location code")
):
    """📊 PyTrends - Interest by Geographic Region"""
    try:
        result = get_pytrends_interest_by_region(keyword, resolution, location)
        if result.get("status") != "success":
            raise HTTPException(status_code=404, detail=result.get("error", "Unable to fetch regional data"))
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@app.get("/api/pytrends/related-queries")
async def pytrends_related_queries(
    keyword: str = Query(..., description="Keyword to analyze"),
    location: str = Query("US", description="Location code")
):
    """📊 PyTrends - Top and Rising Related Queries"""
    try:
        result = get_pytrends_related_queries(keyword, location)
        if result.get("status") != "success":
            raise HTTPException(status_code=404, detail=result.get("error", "Unable to fetch related queries"))
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


# ============================================================
# Serve Frontend
# ============================================================
@app.get("/")
async def serve_frontend():
    """Serve the Keyword Intelligence + Ads frontend"""
    frontend_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "frontend.html")
    return FileResponse(frontend_path, media_type="text/html")
