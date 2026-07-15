import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx

from gpt_researcher.retrievers.openalex.openalex import OpenAlexSearch
from gpt_researcher.actions.query_processing import get_search_results


def make_response(status_code=200, payload=None, headers=None):
    response = MagicMock()
    response.status_code = status_code
    response.headers = headers or {}
    response.json.return_value = payload if payload is not None else {"results": []}
    return response


class OpenAlexRetrieverTests(unittest.IsolatedAsyncioTestCase):
    def client_patch(self, responses):
        client = AsyncMock()
        client.get.side_effect = responses
        context = AsyncMock()
        context.__aenter__.return_value = client
        context.__aexit__.return_value = None
        return patch(
            "gpt_researcher.retrievers.openalex.openalex.httpx.AsyncClient",
            return_value=context,
        ), client

    async def test_search_maps_academic_fields_and_reconstructs_abstract(self):
        work = {
            "id": "https://openalex.org/W1",
            "title": "  Railway   Diagnosis  ",
            "doi": "https://doi.org/10.1000/test",
            "publication_year": 2024,
            "cited_by_count": 12,
            "authorships": [
                {"author": {"display_name": "A. Author"}},
                {"author": {}},
            ],
            "primary_location": {
                "landing_page_url": "https://publisher.test/paper",
                "source": {"display_name": "Railway Journal"},
            },
            "abstract_inverted_index": {"Fault": [1], "Railway": [0]},
        }
        client_patch, client = self.client_patch(
            [make_response(payload={"results": [work]})]
        )

        with client_patch:
            result = await OpenAlexSearch("switch fault").search(max_results=10)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["title"], "Railway Diagnosis")
        self.assertEqual(result[0]["href"], "https://doi.org/10.1000/test")
        self.assertEqual(result[0]["body"], "Railway Fault")
        self.assertEqual(result[0]["authors"], ["A. Author"])
        self.assertEqual(result[0]["year"], 2024)
        self.assertEqual(result[0]["venue"], "Railway Journal")
        self.assertEqual(result[0]["citation_count"], 12)
        self.assertEqual(result[0]["source_type"], "academic_paper")
        self.assertEqual(result[0]["retriever"], "openalex")
        client.get.assert_awaited_once()

    async def test_search_preserves_missing_fields_and_deduplicates(self):
        works = [
            {
                "id": "https://openalex.org/W1",
                "title": "Same Paper",
                "doi": "https://doi.org/10.1000/same",
            },
            {
                "id": "https://openalex.org/W2",
                "title": "Duplicate DOI",
                "doi": "https://doi.org/10.1000/SAME",
            },
            {"id": "https://openalex.org/W3", "title": "  Same   Paper  "},
        ]
        client_patch, _client = self.client_patch(
            [make_response(payload={"results": works})]
        )

        with client_patch:
            result = await OpenAlexSearch("query").search()

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["authors"], [])
        self.assertIsNone(result[0]["year"])
        self.assertIsNone(result[0]["venue"])
        self.assertIsNone(result[0]["citation_count"])
        self.assertEqual(result[0]["body"], "")

    async def test_search_returns_empty_results(self):
        client_patch, _client = self.client_patch(
            [make_response(payload={"results": []})]
        )
        with client_patch:
            self.assertEqual(await OpenAlexSearch("query").search(), [])

    async def test_timeout_retries_three_total_attempts_then_returns_empty(self):
        request = httpx.Request("GET", OpenAlexSearch.BASE_URL)
        timeout = httpx.ReadTimeout("timeout", request=request)
        client_patch, client = self.client_patch([timeout, timeout, timeout])

        with client_patch, patch(
            "gpt_researcher.retrievers.openalex.openalex.asyncio.sleep",
            new=AsyncMock(),
        ):
            result = await OpenAlexSearch("query").search()

        self.assertEqual(result, [])
        self.assertEqual(client.get.await_count, 3)

    async def test_429_honors_retry_after_and_retries(self):
        client_patch, client = self.client_patch(
            [
                make_response(status_code=429, headers={"Retry-After": "2"}),
                make_response(payload={"results": []}),
            ]
        )
        sleep = AsyncMock()

        with client_patch, patch(
            "gpt_researcher.retrievers.openalex.openalex.asyncio.sleep",
            new=sleep,
        ):
            result = await OpenAlexSearch("query").search()

        self.assertEqual(result, [])
        self.assertEqual(client.get.await_count, 2)
        sleep.assert_awaited_once_with(2.0)


class SearchResultAdapterTests(unittest.IsolatedAsyncioTestCase):
    async def test_supports_synchronous_and_asynchronous_retrievers(self):
        class SyncRetriever:
            def __init__(self, query, query_domains=None):
                pass

            def search(self):
                return [{"title": "sync"}]

        class AsyncRetriever:
            def __init__(self, query, query_domains=None):
                pass

            async def search(self):
                return [{"title": "async"}]

        sync_result = await get_search_results("query", SyncRetriever)
        async_result = await get_search_results("query", AsyncRetriever)

        self.assertEqual(sync_result, [{"title": "sync"}])
        self.assertEqual(async_result, [{"title": "async"}])


if __name__ == "__main__":
    unittest.main()
