"""Asynchronous OpenAlex scholarly works retriever."""

import asyncio
import logging
import os
import re
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class OpenAlexSearch:
    BASE_URL = "https://api.openalex.org/works"
    VALID_SORT_CRITERIA = (
        "relevance_score:desc",
        "cited_by_count:desc",
        "publication_date:desc",
    )
    MAX_ATTEMPTS = 3
    USER_AGENT = "GPT-Researcher/0.14 OpenAlexRetriever"

    def __init__(
        self,
        query: str,
        headers: dict[str, str] | None = None,
        sort: str = "relevance_score:desc",
        query_domains=None,
        timeout: float = 10.0,
    ):
        if sort not in self.VALID_SORT_CRITERIA:
            raise ValueError(f"Invalid sort criterion: {sort}")
        self.query = query
        self.sort = sort
        self.timeout = timeout
        self.headers = {"User-Agent": self.USER_AGENT, **(headers or {})}
        self.email = os.environ.get("OPENALEX_EMAIL")
        self.api_key = os.environ.get("OPENALEX_API_KEY")

    async def search(self, max_results: int = 10) -> list[dict[str, Any]]:
        params = {
            "search": self.query,
            "per_page": min(max_results, 25),
            "sort": self.sort,
        }
        if self.email:
            params["mailto"] = self.email
        if self.api_key:
            params["api_key"] = self.api_key

        async with httpx.AsyncClient(
            headers=self.headers,
            timeout=self.timeout,
        ) as client:
            for attempt in range(self.MAX_ATTEMPTS):
                try:
                    response = await client.get(self.BASE_URL, params=params)
                    if response.status_code == 429:
                        if attempt == self.MAX_ATTEMPTS - 1:
                            return []
                        await asyncio.sleep(self._retry_delay(response, attempt))
                        continue
                    if 500 <= response.status_code < 600:
                        if attempt == self.MAX_ATTEMPTS - 1:
                            return []
                        await asyncio.sleep(attempt + 1)
                        continue
                    if response.status_code >= 400:
                        return []
                    payload = response.json()
                    results = payload.get("results", []) if isinstance(payload, dict) else []
                    return self._normalize_results(results)
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    logger.warning("OpenAlex request attempt %s failed: %s", attempt + 1, exc)
                    if attempt == self.MAX_ATTEMPTS - 1:
                        return []
                    await asyncio.sleep(attempt + 1)
                except (TypeError, ValueError):
                    return []
        return []

    @staticmethod
    def _retry_delay(response, attempt: int) -> float:
        try:
            return min(max(float(response.headers.get("Retry-After", "")), 0.0), 30.0)
        except (TypeError, ValueError):
            return float(attempt + 1)

    @classmethod
    def _normalize_results(cls, results: list[dict]) -> list[dict[str, Any]]:
        normalized = []
        seen_dois: set[str] = set()
        seen_urls: set[str] = set()
        seen_titles: set[str] = set()

        for work in results:
            title = cls._clean_text(work.get("title"))
            doi = cls._clean_text(work.get("doi")) or None
            url = cls._pick_href(work)
            doi_key = doi.lower() if doi else None
            url_key = url.rstrip("/").lower() if url else None
            title_key = title.casefold()

            if (
                (doi_key and doi_key in seen_dois)
                or (url_key and url_key in seen_urls)
                or (title_key and title_key in seen_titles)
            ):
                continue

            authors = [
                name
                for authorship in work.get("authorships") or []
                if (name := cls._clean_text((authorship.get("author") or {}).get("display_name")))
            ]
            primary_location = work.get("primary_location") or {}
            venue = cls._clean_text((primary_location.get("source") or {}).get("display_name")) or None
            abstract = cls._reconstruct_abstract(work.get("abstract_inverted_index"))
            normalized.append(
                {
                    "title": title,
                    "href": url,
                    "body": abstract or "",
                    "authors": authors,
                    "year": work.get("publication_year"),
                    "doi": doi,
                    "venue": venue,
                    "citation_count": work.get("cited_by_count"),
                    "source_type": "academic_paper",
                    "retriever": "openalex",
                }
            )
            if doi_key:
                seen_dois.add(doi_key)
            if url_key:
                seen_urls.add(url_key)
            if title_key:
                seen_titles.add(title_key)
        return normalized

    @classmethod
    def _pick_href(cls, work: dict) -> str | None:
        doi = cls._clean_text(work.get("doi"))
        if doi:
            return doi
        primary = work.get("primary_location") or {}
        landing_page = cls._clean_text(primary.get("landing_page_url"))
        return landing_page or cls._clean_text(work.get("id")) or None

    @staticmethod
    def _clean_text(value: Any) -> str:
        if not isinstance(value, str):
            return ""
        return re.sub(r"\s+", " ", value).strip()

    @staticmethod
    def _reconstruct_abstract(inverted: dict | None) -> str | None:
        if not inverted:
            return None
        positions = [
            (position, word)
            for word, indexes in inverted.items()
            for position in indexes
        ]
        positions.sort(key=lambda item: item[0])
        return " ".join(word for _, word in positions)
