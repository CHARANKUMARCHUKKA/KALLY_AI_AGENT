"""
Research Agent for Kally.
Performs web information retrieval, DuckDuckGo searches, weather synthesis,
and multi-source research with citation extraction.
Operates gracefully offline when internet connection is unavailable.
"""

from typing import Dict, Any, List
from kally.tools.web_tools import WebTools
from kally.config import Config


class ResearchAgent:
    def __init__(self):
        self.name = "ResearchAgent"

    def search(self, query: str, max_results: int = 4) -> Dict[str, Any]:
        """Runs web search with DuckDuckGo."""
        results = WebTools.web_search(query, max_results=max_results)
        return {
            "status": "success",
            "query": query,
            "count": len(results),
            "results": results
        }

    def research_topic(self, topic: str) -> Dict[str, Any]:
        """Conducts structured topic synthesis and citation gathering."""
        search_res = WebTools.web_search(topic, max_results=4)
        citations = []
        summary_points = []

        for r in search_res:
            snippet = r.get("snippet", "").strip()
            url = r.get("url", "")
            title = r.get("title", "")
            if snippet and not snippet.startswith("No direct search excerpts") and not snippet.startswith("Could not perform"):
                summary_points.append(f"• {snippet}")
                if url:
                    citations.append(url)

        if not summary_points:
            synthesis = f"Sir, no live search snippets were retrieved for '{topic}'. The system is operating offline or no instant knowledge match was found."
        else:
            synthesis = f"Research briefing on '{topic}':\n" + "\n".join(summary_points[:4])

        return {
            "status": "success",
            "topic": topic,
            "synthesis": synthesis,
            "citations": list(set(citations))
        }

    def get_weather(self, city: str = "auto") -> Dict[str, Any]:
        """Fetches current weather for a specified location."""
        report = WebTools.get_weather(city)
        return {
            "status": "success",
            "city": city,
            "report": report
        }

    def read_webpage(self, url: str) -> Dict[str, Any]:
        """Reads and extracts text from a target webpage."""
        content = WebTools.read_webpage(url)
        return {
            "status": "success",
            "url": url,
            "content": content
        }

    def execute_directive(self, directive: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
        """Standard Kally agent directive executor."""
        params = params or {}
        d = directive.upper()

        if d == "WEB_SEARCH":
            query = params.get("query", "")
            max_results = int(params.get("max_results", 4))
            return self.search(query, max_results)

        elif d == "RESEARCH_TOPIC":
            topic = params.get("topic", "")
            return self.research_topic(topic)

        elif d == "GET_WEATHER":
            city = params.get("city", "auto")
            return self.get_weather(city)

        elif d == "READ_URL":
            url = params.get("url", "")
            return self.read_webpage(url)

        return {
            "status": "error",
            "message": f"Unknown directive '{directive}' for ResearchAgent."
        }
