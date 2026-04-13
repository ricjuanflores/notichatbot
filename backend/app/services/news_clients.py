import httpx

from app.config import get_settings


async def fetch_newsapi_headlines(keyword: str) -> tuple[list[dict], str | None]:
    settings = get_settings()
    if not settings.news_api_key:
        return [], "NewsAPI key not configured"
    url = "https://newsapi.org/v2/everything"
    params = {
        "q": keyword or "news",
        "pageSize": 3,
        "sortBy": "relevancy",
        "language": "en",
        "apiKey": settings.news_api_key,
    }
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.get(url, params=params)
            r.raise_for_status()
            data = r.json()
    except Exception as e:
        return [], str(e)
    articles = data.get("articles") or []
    headlines = []
    for a in articles[:3]:
        headlines.append(
            {
                "title": a.get("title") or "",
                "description": (a.get("description") or "")[:400],
                "source": (a.get("source") or {}).get("name") or "",
                "url": a.get("url") or "",
            }
        )
    return headlines, None


async def fetch_gnews_headlines(keyword: str) -> tuple[list[dict], str | None]:
    settings = get_settings()
    if not settings.gnews_api_key:
        return [], "GNews API key not configured"
    url = "https://gnews.io/api/v4/search"
    params = {
        "q": keyword or "news",
        "max": 3,
        "lang": "en",
        "token": settings.gnews_api_key,
    }
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.get(url, params=params)
            r.raise_for_status()
            data = r.json()
    except Exception as e:
        return [], str(e)
    articles = data.get("articles") or []
    headlines = []
    for a in articles[:3]:
        src = a.get("source")
        src_name = src.get("name") if isinstance(src, dict) else (str(src) if src else "")
        headlines.append(
            {
                "title": a.get("title") or "",
                "description": (a.get("content") or a.get("description") or "")[:400],
                "source": src_name,
                "url": a.get("url") or "",
            }
        )
    return headlines, None
