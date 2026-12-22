"""Run real LangGraph routes with an in-memory index and offline providers."""

from copy import deepcopy
from importlib import import_module
import os
import unittest
from unittest.mock import Mock, patch

from travel_agent.data import INITIAL_CITY_RECORDS, LocalCityStore


class TravelGraphTests(unittest.TestCase):
    def setUp(self):
        self.store = LocalCityStore(memory_records=deepcopy(INITIAL_CITY_RECORDS))
        self.enterContext(patch.dict(os.environ, {
            "GROQ_API_KEY": "",
            "LANGCHAIN_TRACING_V2": "false",
            "LANGSMITH_TRACING": "false",
        }))
        with patch.object(LocalCityStore, "build", return_value=self.store):
            graph = import_module("travel_agent.graph")
        self.enterContext(patch.object(graph, "STORE", self.store))
        self.enterContext(patch.object(graph, "get_llm", side_effect=RuntimeError("Offline test")))
        self.search = Mock()
        self.enterContext(patch.dict(graph.TOOLS, {"web_search": self.search}))
        self.weather = self.enterContext(patch.object(graph, "get_weather"))
        self.workflow = graph.build_graph()

    def ask(self, question):
        return self.workflow.invoke(
            {"query": question},
            config={"configurable": {"thread_id": self._testMethodName}},
        )

    def test_known_city_uses_local_index_and_skips_web_search(self):
        forecast = [{
            "date": "2026-11-23",
            "temperature_c": 12.5,
            "condition": "Clear sky",
            "humidity": 60,
            "precipitation_probability": 0,
        }]
        self.weather.return_value = forecast

        state = self.ask("Tell me about Paris")

        self.assertEqual(state["city"], "Paris")
        self.assertEqual(state["route"], "internal")
        self.search.invoke.assert_not_called()
        self.weather.assert_called_once_with("Paris")
        response = state["final_response"]
        self.assertTrue(response["city_summary"].startswith(self.store.get("Paris")["summary"]))
        self.assertIn("Suggested day plan:", response["city_summary"])
        self.assertEqual(response["image_urls"], self.store.get("Paris")["image_urls"])
        self.assertEqual(response["weather_forecast"], forecast)

    def test_missing_city_uses_web_search_and_keeps_plan_on_weather_timeout(self):
        self.assertIsNone(self.store.get("Lisbon"))
        snippet = "Lisbon is known for Alfama, its hilltop viewpoints, and the waterfront in Belem."
        image_url = "https://example.com/lisbon.jpg"
        self.search.invoke.return_value = {
            "matched_city": "Lisbon",
            "source": "test",
            "sources": [{"snippet": snippet}],
            "image_urls": [image_url],
        }
        self.weather.side_effect = TimeoutError("Simulated provider timeout")

        state = self.ask("Tell me about Lisbon")

        self.assertEqual(state["city"], "Lisbon")
        self.assertEqual(state["route"], "web")
        self.search.invoke.assert_called_once_with({"city": "Lisbon"})
        self.weather.assert_called_once_with("Lisbon")
        self.assertEqual(state["errors"], ["Weather forecast is currently unavailable."])
        response = state["final_response"]
        self.assertIn(snippet, response["city_summary"])
        self.assertIn("Suggested day plan:", response["city_summary"])
        self.assertEqual(response["image_urls"], [image_url])
        self.assertEqual(response["weather_forecast"], [])

    def test_weather_question_can_switch_to_a_city_outside_local_index(self):
        self.weather.return_value = []
        self.ask("Tell me about Paris")
        self.weather.reset_mock()
        self.search.invoke.return_value = {}

        state = self.ask("What's the weather in Lisbon?")

        self.assertEqual(state["city"], "Lisbon")
        self.assertFalse(state["refresh_weather_only"])
        self.weather.assert_called_once_with("Lisbon")

    def test_weather_followup_without_destination_reuses_current_city(self):
        self.weather.return_value = []
        self.ask("Tell me about Paris")
        self.weather.reset_mock()

        state = self.ask("What about the weather next week?")

        self.assertEqual(state["city"], "Paris")
        self.assertTrue(state["refresh_weather_only"])
        self.weather.assert_called_once_with("Paris")

    def test_successful_weather_followup_clears_previous_warning(self):
        forecast = [{
            "date": "2026-11-26",
            "temperature_c": 14.0,
            "condition": "Clear sky",
            "humidity": 60,
            "precipitation_probability": 0,
        }]
        self.weather.side_effect = [TimeoutError("Provider timeout"), forecast]

        failed = self.ask("Tell me about Paris")
        self.assertEqual(failed["errors"], ["Weather forecast is currently unavailable."])

        recovered = self.ask("What about the weather next week?")
        self.assertEqual(recovered["errors"], [])
        self.assertEqual(recovered["final_response"]["weather_forecast"], forecast)

    def test_unverified_search_results_do_not_supply_images_or_create_a_city_record(self):
        self.weather.return_value = []
        for match in ("", "Madrid"):
            with self.subTest(match=match):
                self.search.invoke.return_value = {
                    "matched_city": match,
                    "source": "test",
                    "sources": [{"snippet": "Madrid has the Prado Museum."}],
                    "image_urls": ["https://example.com/madrid.jpg"],
                }

                state = self.ask("Tell me about Lisbon")

                self.assertIn("could not verify", state["final_response"]["city_summary"])
                self.assertEqual(state["final_response"]["image_urls"], [])
                self.assertIsNone(self.store.get("Lisbon"))

    def test_verified_search_snippet_is_used_when_summary_model_is_unavailable(self):
        snippet = "Lisbon is known for Alfama and the waterfront in Belem."
        self.search.invoke.return_value = {
            "matched_city": "Lisbon",
            "source": "test",
            "sources": [{"snippet": snippet}],
            "image_urls": [],
        }
        self.weather.return_value = []

        with patch.dict(os.environ, {"GROQ_API_KEY": "offline-test-key"}):
            state = self.ask("Tell me about Lisbon")

        self.assertEqual(state["final_response"]["city_summary"], snippet)
        self.assertEqual(self.store.get("Lisbon")["summary"], snippet)
        self.weather.assert_called_once_with("Lisbon")

    def test_search_provider_failure_does_not_cache_a_city_record(self):
        from requests import Timeout
        from travel_agent import tools

        self.weather.return_value = []
        self.search.invoke.side_effect = tools.web_search.invoke
        with patch.object(tools, "_tavily_search", side_effect=Timeout("Tavily details")), patch.object(
            tools, "_wikipedia_search", side_effect=Timeout("Wikipedia details")
        ) as wikipedia:
            state = self.ask("Tell me about Lisbon")

        self.assertIn("temporarily unavailable", state["final_response"]["city_summary"])
        self.assertNotIn("details", state["final_response"]["city_summary"])
        self.assertEqual(state["final_response"]["image_urls"], [])
        self.assertIsNone(self.store.get("Lisbon"))
        wikipedia.assert_called_once_with("Lisbon")
        self.weather.assert_called_once_with("Lisbon")

    def test_tavily_timeout_falls_back_to_wikipedia(self):
        from requests import Timeout
        from travel_agent import tools

        expected = {"source": "wikipedia", "matched_city": "Lisbon"}
        with patch.object(tools, "_tavily_search", side_effect=Timeout), patch.object(
            tools, "_wikipedia_search", return_value=expected
        ) as wikipedia:
            self.assertEqual(tools.web_search.invoke({"city": "Lisbon"}), expected)
        wikipedia.assert_called_once_with("Lisbon")

    def test_weather_keeps_complete_temperature_days_when_provider_values_are_null(self):
        from travel_agent import tools

        location = Mock()
        location.json.return_value = {"results": [{"latitude": 1, "longitude": 2}]}
        forecast = Mock()
        forecast.json.return_value = {"daily": {
            "time": ["2026-11-30", "2026-12-01"],
            "temperature_2m_max": [None, 18],
            "temperature_2m_min": [None, 12],
            "weather_code": [None, None],
            "relative_humidity_2m_mean": [None, None],
            "precipitation_probability_max": [None, None],
        }}
        self.weather.side_effect = tools.fetch_weather
        with patch.object(tools.SESSION, "get", side_effect=[location, forecast]):
            state = self.ask("Tell me about Paris")

        self.assertEqual(state["errors"], [])
        self.assertEqual(state["final_response"]["weather_forecast"], [{
            "date": "2026-12-01",
            "temperature_c": 15.0,
            "condition": "Unavailable",
            "humidity": None,
            "precipitation_probability": None,
        }])
        forecast.json.return_value["daily"]["temperature_2m_max"] = [None, None]
        with patch.object(tools.SESSION, "get", side_effect=[location, forecast]):
            state = self.ask("What about the weather next week?")
        self.assertEqual(state["final_response"]["weather_forecast"], [])
        self.assertEqual(state["errors"], ["Weather forecast is currently unavailable."])

    def test_malformed_image_entries_do_not_break_verified_results(self):
        image = "https://example.com/lisbon.jpg"
        self.search.invoke.return_value = {
            "matched_city": "Lisbon",
            "sources": [{"snippet": "Lisbon is known for Alfama."}],
            "image_urls": [None, {"unexpected": image}, f" {image} ", image],
        }
        self.weather.return_value = []

        state = self.ask("Tell me about Lisbon")

        self.assertEqual(state["final_response"]["image_urls"], [image])
        self.assertEqual(self.store.get("Lisbon")["image_urls"], [image])

    def test_destination_names_keep_accents_and_non_latin_letters(self):
        self.weather.return_value = []
        for query, city in (("Tell me about São Paulo", "São Paulo"), ("Tell me about 東京", "東京")):
            with self.subTest(city=city):
                self.search.invoke.return_value = {
                    "matched_city": city,
                    "sources": [{"snippet": f"Travel information for {city}."}],
                    "image_urls": [],
                }
                state = self.ask(query)
                self.assertEqual(state["city"], city)
                self.weather.assert_called_with(city)
                self.assertIn(f"Travel information for {city}.", state["final_response"]["city_summary"])
                self.assertIsNotNone(self.store.get(city))

    def test_wikipedia_result_without_images_leaves_the_gallery_empty(self):
        from travel_agent import tools

        self.weather.return_value = []
        self.search.invoke.side_effect = tools.web_search.invoke
        summary = Mock(ok=True)
        summary.json.return_value = {
            "title": "Lisbon",
            "extract": "Lisbon is the capital of Portugal.",
        }
        with patch.dict(os.environ, {"TAVILY_API_KEY": ""}), patch.object(
            tools.SESSION, "get", return_value=summary
        ):
            state = self.ask("Tell me about Lisbon")

        self.assertIn("Lisbon is the capital", state["final_response"]["city_summary"])
        self.assertEqual(state["final_response"]["image_urls"], [])
        self.assertEqual(self.store.get("Lisbon")["image_urls"], [])

    def test_optional_tavily_image_field_does_not_discard_search_results(self):
        from travel_agent import tools

        self.weather.return_value = []
        self.search.invoke.side_effect = tools.web_search.invoke
        response = Mock()
        snippet = "Lisbon is the capital of Portugal."
        response.json.return_value = {
            "results": [{"title": "Lisbon", "content": snippet, "url": "https://example.com/lisbon"}],
            "images": None,
        }
        with patch.dict(os.environ, {"TAVILY_API_KEY": "offline-test-key"}), patch.object(
            tools.SESSION, "post", return_value=response
        ), patch.object(tools, "_wikipedia_search") as wikipedia:
            state = self.ask("Tell me about Lisbon")

        wikipedia.assert_not_called()
        self.assertIn(snippet, state["final_response"]["city_summary"])
        self.assertEqual(state["final_response"]["image_urls"], [])

    def test_malformed_image_collection_does_not_break_verified_results(self):
        self.weather.return_value = []
        self.search.invoke.return_value = {
            "matched_city": "Lisbon",
            "sources": [{"snippet": "Lisbon is known for Alfama."}],
            "image_urls": "https://example.com/lisbon.jpg",
        }

        state = self.ask("Tell me about Lisbon")

        self.assertIn("Lisbon is known for Alfama.", state["final_response"]["city_summary"])
        self.assertEqual(state["final_response"]["image_urls"], [])

    def test_search_does_not_treat_partial_words_or_request_echoes_as_city_matches(self):
        self.weather.return_value = []
        self.search.invoke.return_value = {
            "city": "York",
            "matched_city": "Yorkshire",
            "source_url": "https://example.com/travel/yorkshire",
            "sources": [{"snippet": "Yorkshire is a historic county."}],
        }

        state = self.ask("Tell me about York")
        self.assertIn("could not verify", state["final_response"]["city_summary"])
        self.assertIsNone(self.store.get("York"))

        self.search.invoke.return_value.pop("matched_city")
        state = self.ask("Tell me about York")
        self.assertIn("could not verify", state["final_response"]["city_summary"])
        self.assertIsNone(self.store.get("York"))

    def test_search_result_title_can_verify_a_destination_missing_from_its_snippet(self):
        from travel_agent import tools

        self.weather.return_value = []
        self.search.invoke.side_effect = tools.web_search.invoke
        response = Mock()
        snippet = "Explore the old city walls and visit the cathedral."
        response.json.return_value = {
            "results": [{"title": "York visitor guide", "content": snippet, "url": "https://example.com/guide"}],
        }
        with patch.dict(os.environ, {"TAVILY_API_KEY": "offline-test-key"}), patch.object(
            tools.SESSION, "post", return_value=response
        ):
            state = self.ask("Tell me about York")

        self.assertIn(snippet, state["final_response"]["city_summary"])
        self.assertEqual(self.store.get("York")["summary"], snippet)

    def test_tavily_summary_and_cache_exclude_results_about_other_destinations(self):
        from travel_agent import tools

        self.weather.return_value = []
        self.search.invoke.side_effect = tools.web_search.invoke
        response = Mock()
        response.json.return_value = {"results": [
            {"title": "Madrid guide", "content": "Visit the Prado.", "url": "https://example.com/madrid"},
            {"title": "Lisbon guide", "content": "Walk through Alfama.", "url": "https://example.com/lisbon"},
        ]}
        with patch.dict(os.environ, {"TAVILY_API_KEY": "offline-test-key"}), patch.object(
            tools.SESSION, "post", return_value=response
        ):
            state = self.ask("Tell me about Lisbon")

        summary = state["final_response"]["city_summary"]
        self.assertIn("Walk through Alfama.", summary)
        self.assertNotIn("Visit the Prado.", summary)
        record = self.store.get("Lisbon")
        self.assertEqual(record["summary"], "Walk through Alfama.")
        self.assertEqual(record["source_url"], "https://example.com/lisbon")

    def test_cache_write_failure_does_not_discard_live_search_results(self):
        snippet = "Lisbon is known for Alfama."
        self.search.invoke.return_value = {
            "matched_city": "Lisbon",
            "sources": [{"snippet": snippet}],
            "image_urls": [],
        }
        self.weather.return_value = []
        with patch.object(self.store, "upsert", side_effect=OSError("cache unavailable")), self.assertLogs(
            "travel_agent.graph", level="WARNING"
        ) as log:
            state = self.ask("Tell me about Lisbon")

        self.assertIn(snippet, state["final_response"]["city_summary"])
        self.assertIn("Could not cache travel search result (OSError)", log.output[0])
        self.assertIsNone(self.store.get("Lisbon"))
        self.weather.assert_called_once_with("Lisbon")

    def test_cache_read_failure_uses_live_search_for_an_uncached_city(self):
        self.store.collection = Mock()
        self.store.collection.get.side_effect = OSError("cache unavailable")
        self.weather.return_value = []
        self.search.invoke.return_value = {
            "matched_city": "Lisbon",
            "sources": [{"snippet": "Lisbon is known for Alfama."}],
            "image_urls": ["https://example.com/lisbon.jpg"],
        }
        with self.assertLogs("travel_agent.data", level="WARNING") as log:
            state = self.ask("Tell me about Lisbon")

        self.assertEqual(state["route"], "web")
        self.search.invoke.assert_called_once_with({"city": "Lisbon"})
        self.assertIn("Lisbon is known for Alfama.", state["final_response"]["city_summary"])
        self.assertIn("Could not read cached city record (OSError)", log.output[0])

    def test_forecast_for_a_named_city_switches_destinations_but_time_only_keeps_the_city(self):
        self.weather.return_value = []
        self.search.invoke.return_value = {}
        self.ask("Tell me about Paris")
        self.weather.reset_mock()

        self.assertEqual(self.ask("Forecast for Lisbon")["city"], "Lisbon")
        self.assertEqual(self.ask("Weather for tomorrow?")["city"], "Lisbon")
        self.assertEqual(self.ask("Weather in 3 days?")["city"], "Lisbon")
        self.assertEqual([call.args for call in self.weather.call_args_list], [("Lisbon",)] * 3)
