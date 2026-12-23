# 🌍 Multi-Modal Travel Agent

## Recruiter quick view

**Problem:** Travel research often requires switching between destination context, search results, weather and images.

**Solution:** A Streamlit travel assistant orchestrated with LangGraph that routes questions between retrieval and web search and brings together weather and image context.

**What to inspect:** Conditional routing, tool integrations, vector retrieval, error handling and the UI workflow described below.

**Repository navigation:** The application source is in the `multi-modal-travel-agent/` directory; that is the canonical code.

**Test coverage:** GitHub Actions runs the repository smoke checks and two offline tests of the compiled LangGraph workflow.


<p align="center">
  <b>An AI-powered travel assistant that brings travel information together through intelligent search, knowledge retrieval, and contextual insights.</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/LangGraph-6C47FF?style=for-the-badge" />
  <img src="https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" />
  <img src="https://img.shields.io/badge/ChromaDB-Vector%20Database-2E8B57?style=for-the-badge" />
</p>

## Canonical source and exact setup

The runnable source is in [`multi-modal-travel-agent/`](multi-modal-travel-agent/). Its [app-specific README](multi-modal-travel-agent/README.md) is the authoritative guide for dependencies and model configuration. From the repository root:

```bash
cd multi-modal-travel-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill in GROQ_API_KEY (TAVILY_API_KEY is optional)
streamlit run app.py
```

Optional: set `TAVILY_API_KEY` for Tavily search; otherwise the implementation describes a Wikipedia fallback. The app-specific README documents Groq Llama 3.3 and a fallback embedding strategy. Verify provider model access and API compatibility before claiming successful execution. [View workflow graph](multi-modal-travel-agent/graph.png).

## Offline workflow examples

| Example request | Expected workflow result |
| --- | --- |
| Tell me about Paris | Uses the local city record, skips web search, and includes the itinerary, images, and simulated forecast. |
| Tell me about Lisbon | Searches the web after a local miss. A simulated weather timeout leaves the forecast empty while preserving the search-based itinerary and image results. |

These tests run with an in-memory city index and simulated provider responses and require no API keys. Run them from the repository root after installing the app dependencies.

```bash
PYTHONPATH=multi-modal-travel-agent python -m unittest discover -s tests -v
```

[Workflow tests](tests/test_graph_routes.py) · [GitHub Actions](https://github.com/sumitgole011/Multi-modal-travel-agent/actions/workflows/source-checks.yml)

## ✨ About the Project

**Multi-Modal Travel Agent** is an AI-powered application designed to streamline travel information discovery using modern AI orchestration techniques.

Built with **LangGraph and Streamlit**, the application routes user queries between vector-database retrieval and web search. It also supports parallel retrieval of weather forecasts and destination images, helping bring relevant travel context into a structured, user-friendly interface.

The project demonstrates how multiple information sources and AI components can work together in a single travel assistant.

## 🚀 Key Features

- 🧠 **AI Workflow Orchestration:** Coordinates the application workflow using LangGraph.
- 🔀 **Intelligent Routing:** Uses conditional logic to route queries between vector retrieval and web search.
- 🔎 **Knowledge Retrieval:** Uses ChromaDB to retrieve relevant information from a vector database.
- 🌐 **Web Search:** Supplements retrieved knowledge with web-based information.
- 🌦️ **Weather Integration:** Fetches weather forecasts as additional travel context.
- 🖼️ **Destination Images:** Retrieves location-related imagery.
- ⚡ **Parallel Processing:** Fetches weather and image information concurrently.
- 🎨 **Interactive UI:** Provides a streamlined interface through Streamlit.
- 📋 **Structured Responses:** Organizes information into readable results.

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application development |
| LangGraph | AI workflow orchestration and conditional routing |
| Streamlit | Interactive user interface |
| ChromaDB | Vector storage and semantic retrieval |
| Groq (Llama 3.3) | Language-model integration |
| Tavily / Wikipedia | Web search for unknown cities |
| Open-Meteo | Weather forecasts (no API key) |

## 🏗️ How It Works

The application follows a multi-step AI workflow:

**1. User Query** → The user submits a travel-related question through the interface.

**2. Workflow Orchestration** → LangGraph coordinates the execution flow.

**3. Conditional Routing** → The workflow directs the query to vector retrieval or web search according to its routing logic.

**4. Context Gathering** → Relevant information is retrieved, while weather and destination-image requests can run in parallel.

**5. Response Preparation** → The collected information is organized into a structured response.

**6. User Interface** → Streamlit presents the results in an accessible format.

## 🧰 Core Concepts Demonstrated

- Graph-based AI agent workflows
- Conditional routing and task orchestration
- Vector databases and semantic retrieval
- Integration of external information sources
- Concurrent information fetching
- Interactive application development with Streamlit

## 📦 Getting Started

Use the exact setup in [Canonical source and exact setup](#canonical-source-and-exact-setup) above: dependencies are pinned in `multi-modal-travel-agent/requirements.txt`, keys go in `multi-modal-travel-agent/.env` (copy `.env.example`), and the app starts with `streamlit run app.py` from that directory. `GROQ_API_KEY` is required for the LLM path; `TAVILY_API_KEY` is optional (Wikipedia fallback) and weather needs no key. The offline tests need no keys at all.

## 💡 Potential Applications

- Travel destination discovery
- Context-aware travel information retrieval
- Weather-aware destination exploration
- AI-assisted research using multiple information sources
- Combining indexed knowledge with live search results

## 🔮 Future Enhancements

- 🗺️ Personalized, multi-day itinerary generation
- 💰 Travel budget estimation and cost comparison
- 🏨 Hotel and accommodation recommendations
- 🚆 Multi-modal transport planning
- 📅 Trip scheduling and itinerary management
- 🌐 Multilingual travel assistance
- 🚀 Cloud deployment and automated testing

These are potential extensions and are not necessarily part of the current implementation.

## 👨‍💻 Author

**Sumit Gole**

- GitHub: [@sumitgole011](https://github.com/sumitgole011)
- Repository: [Multi-Modal Travel Agent](https://github.com/sumitgole011/multi-modal-travel-agent)

---

<p align="center">
  <b>Exploring the intersection of AI agents, intelligent retrieval, and travel technology.</b>
</p>
