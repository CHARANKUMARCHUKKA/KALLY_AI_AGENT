"""
Web and information retrieval tools for Kally.
Provides web search, weather, and live data lookup without needing paid APIs.
"""

import httpx
from datetime import datetime
from typing import Dict, Any, List


class WebTools:
    @staticmethod
    def get_current_time(timezone: str = "Local") -> str:
        """Returns the precise current date and time."""
        now = datetime.now()
        return now.strftime("%A, %B %d, %Y at %I:%M:%S %p")

    @staticmethod
    def get_weather(city: str = "auto") -> str:
        """Fetches current weather and forecast for any city using open weather endpoint."""
        try:
            target = f"https://wttr.in/{city}?format=%C+%t+(feels+like+%f)+Humidity:+%h+Wind:+%w"
            resp = httpx.get(target, timeout=5.0, headers={"User-Agent": "curl/7.68.0"})
            if resp.status_code == 200:
                return f"Weather report for {city}: {resp.text.strip()}"
            return "Unable to fetch weather data at the moment."
        except Exception as e:
            return f"Weather lookup error: {str(e)}"

    @staticmethod
    def web_search(query: str, max_results: int = 4) -> List[Dict[str, str]]:
        """Performs a web search using DuckDuckGo Instant Answer and Lite HTML API."""
        results = []
        try:
            # 1. Try DuckDuckGo Instant Answer API
            resp = httpx.get(
                "https://api.duckduckgo.com/",
                params={"q": query, "format": "json", "no_html": "1", "skip_disambig": "1"},
                timeout=6.0,
                headers={"User-Agent": "Kally-Personal-Assistant/1.0"}
            )
            if resp.status_code == 200:
                data = resp.json()
                abstract = data.get("AbstractText")
                heading = data.get("Heading")
                if abstract:
                    results.append({"title": heading or query, "snippet": abstract, "url": data.get("AbstractURL", "")})

                # Related topics
                for topic in data.get("RelatedTopics", [])[:max_results]:
                    if "Text" in topic:
                        results.append({"title": topic.get("FirstURL", ""), "snippet": topic.get("Text", ""), "url": topic.get("FirstURL", "")})

            # If no instant results, do HTML scrape fallback
            if not results:
                html_resp = httpx.get(
                    "https://html.duckduckgo.com/html/",
                    params={"q": query},
                    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
                    timeout=6.0
                )
                if html_resp.status_code == 200:
                    from re import findall
                    snippets = findall(r'<a class="result__snippet[^>]*>(.*?)</a>', html_resp.text)
                    titles = findall(r'<a class="result__url[^>]*>(.*?)</a>', html_resp.text)
                    for t, s in zip(titles[:max_results], snippets[:max_results]):
                        clean_s = s.replace("<b>", "").replace("</b>", "").strip()
                        results.append({"title": query, "snippet": clean_s, "url": t.strip()})

            if not results:
                results.append({"title": query, "snippet": f"No direct search excerpts found for '{query}'.", "url": ""})

            return results
        except Exception as e:
            return [{"title": "Search Error", "snippet": f"Could not perform search: {str(e)}", "url": ""}]

    @staticmethod
    def read_webpage(url: str) -> str:
        """Fetches and cleans text content from a given webpage."""
        try:
            resp = httpx.get(url, timeout=8.0, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            if resp.status_code == 200:
                from re import sub
                text = sub(r'<script.*?</script>', '', resp.text, flags=34) # DOTALL | IGNORECASE
                text = sub(r'<style.*?</style>', '', text, flags=34)
                text = sub(r'<[^<]+?>', ' ', text)
                text = ' '.join(text.split())
                return text[:3000] # return first 3k chars
            return f"Failed to retrieve page, HTTP {resp.status_code}"
        except Exception as e:
            return f"Error reading page: {str(e)}"

