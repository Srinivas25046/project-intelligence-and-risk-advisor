# Project Intelligence & Risk Advisor v2

### AI-Powered Enterprise Project Analysis, Live Risk Monitoring & Decision Support

An AI-driven project intelligence platform that transforms unstructured enterprise project documents into actionable insights using Retrieval-Augmented Generation (RAG), specialized AI agents, and explainable project health scoring.

The platform identifies project risks, scope gaps, blockers, and action items through an interactive Streamlit dashboard. Its live update workflow automatically reassesses project health and refreshes dashboard views when source documents change.

---

## Overview

Project teams work with multiple documents, including project proposals, status reports, meeting notes, requirements, and defect trackers. Manually reviewing these documents makes it difficult to identify risks, track blockers, and maintain a consolidated view of project health.

**Project Intelligence & Risk Advisor** automates project document analysis and transforms unstructured information into structured, actionable project intelligence. As new information becomes available, the application can update its knowledge base and regenerate insights without requiring a complete re-upload of the project documents.

## Features

### 1. Multi-Format Document Ingestion
- Supports PDF, DOCX, CSV, and TXT documents, including minutes of meetings, status reports, and task trackers.
- Extracts and normalizes document content for semantic retrieval and AI analysis.
- Uses row-based chunking and row metadata for CSV files.

### 2. Retrieval-Augmented Generation (RAG)
- Recursive text chunking with a default chunk size of 500 characters and overlap of 50 characters for unstructured documents.
- Semantic embeddings using Sentence Transformers (`all-MiniLM-L6-v2`).
- Persistent vector storage and semantic retrieval using ChromaDB.
- Additional retrieval queries, metadata filters, and inclusion of the latest ingestion batch to improve context coverage.

### 3. Multi-Agent Project Analysis

Specialized AI components analyze:
- **Scope:** Project goals, deliverables, milestones, and responsibilities.
- **Risks:** Open risks, severity, probability, impact, mitigation, source filenames, and delivery forecast.
- **Blockers:** Active impediments and action items, including ownership and status.
- **Documentation:** Structured project-management outputs generated from existing insights.

The three extraction agents execute sequentially using a shared knowledge base. Their instructions favor recent project updates and aim to exclude resolved risks and blockers.

### 4. Multi-Provider LLM Support
- Google Gemini
- Groq
- Cloudflare Workers AI

The LLM client attempts providers in the configured priority order. API failures, empty responses, and invalid JSON objects can trigger fallback to another provider. This improves resilience but does not guarantee valid field-level schemas or factual accuracy.

### 5. Automated Documentation

Generate project-management artifacts on demand:
- Agile user stories
- Project risk registers
- Action-item lists

Export individual reports or a combined report as Microsoft Word documents (`.docx`). Generated documentation is invalidated after successful insight refreshes so it can be regenerated from current project information.

### 6. Explainable Project Health Score
- Deterministic scoring based on scope clarity, timeline risk, and blocker load.
- Health status classification: Healthy, At Risk, or Critical.
- Component-level score breakdown and rationale.
- Run-by-run health history with changes in health, risk counts, and blocker counts.

### 7. Conversational Project Assistant
- Ask project-specific questions using retrieved document excerpts and previously extracted insights.
- Retains limited conversational context within the active assistant session.
- Reinitializes after a successful project refresh so its project brief reflects updated insights.

### 8. Incremental Document Updates
- Detect new, modified, and deleted files using an MD5-based content fingerprint manifest.
- Generate embeddings only for new or modified documents during normal incremental updates.
- Remove outdated chunks when source documents are replaced or deleted.
- Rebuild the collection during initial analysis or manual recovery from a failed refresh.

### 9. Interactive Dashboard
- Consolidated project summary and key performance indicators.
- Overall health gauge and health trend chart.
- Scope, risk, and blocker views.
- Probability-impact risk matrix with priority classification and marker overlap handling.
- Documentation export and floating conversational assistant.

### 10. Live Project Risk Dashboard

The live dashboard extends incremental document processing into an automatic, change-driven analysis workflow.

- **Automatic source monitoring:** Checks the server's `data/raw/` directory every 10 seconds while live updates are enabled and the Streamlit session is active.
- **Automatic risk reassessment:** Re-executes the scope, risk, and blocker agents when supported source files change.
- **Dynamic dashboard refresh:** Updates health scores, risk and blocker counts, risk matrix, scope insights, action items, and health history after successful analysis.
- **Manual refresh:** Provides a live-update toggle and a **Refresh Insights Now** button.
- **Freshness indicators:** Displays detected changes, the last successful refresh timestamp for the session, and stale-data warnings.
- **Failure handling:** Pauses automatic analysis retries after a refresh failure and supports manual retry with index rebuilding.
- **Efficient API usage:** Unchanged sources do not trigger additional embedding generation or extraction-agent calls during polling.

The 10-second interval refers to change detection, not a guaranteed end-to-end analysis time. Analysis duration depends on document size, embeddings, and LLM provider response times.

---

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Frontend | Streamlit |
| Live Update Mechanism | Streamlit fragments and periodic file polling |
| Visualization | Plotly |
| PDF Processing | pypdf |
| Word Documents | python-docx |
| Data Processing | pandas |
| Text Chunking | LangChain text splitters |
| Embeddings | Sentence Transformers |
| Embedding Model | all-MiniLM-L6-v2 |
| Vector Database | ChromaDB |
| LLM Integration | OpenAI-compatible Python SDK |
| LLM Providers | Gemini, Groq, Cloudflare Workers AI |
| Change Detection | hashlib (MD5) |
| Structured Data and Persistence | JSON |
| Environment Configuration | python-dotenv |
| Testing | Python unittest (optional live-update tests) |

---

## System Architecture

```mermaid
flowchart TD
    A[Project documents: PDF, DOCX, CSV, TXT] --> B[Source folder: data/raw]
    B --> C[Initial analysis or live/manual refresh]
    C --> D[Compare file fingerprints with manifest]
    D --> E{Changes detected or rebuild required?}
    E -->|No| F[Keep current dashboard]
    E -->|Yes| G[Load and chunk new or changed documents]
    G --> H[Remove outdated or deleted chunks]
    H --> I[Generate embeddings and update ChromaDB]
    I --> J[Retrieve project context]
    J --> K[Scope, risk, and blocker agents]
    K --> L[Structured JSON insights]
    L --> M[Calculate project health score]
    M --> N[Save insights and health history]
    N --> O[Update ingestion manifest]
    O --> P[Refresh Streamlit dashboard]
    P --> Q[Dashboard, health, scope, risks, matrix, blockers]
    P --> R[On-demand documentation and export]
    P --> S[Conversational assistant]
```

## Live Update Workflow

| Stage | Operation |
|---|---|
| 1. Monitor | Scan supported files and calculate their content fingerprints. |
| 2. Detect | Compare the current fingerprints with the last successfully analyzed source state. |
| 3. Ingest | Load and chunk new or modified files; remove outdated or deleted file chunks. |
| 4. Index | Generate embeddings for changed content and update ChromaDB. |
| 5. Analyze | Execute the three extraction agents against the updated knowledge base. |
| 6. Score | Calculate project health from newly generated insights. |
| 7. Persist | Save insights, invalidate old reports, record health history, and update the manifest. |
| 8. Refresh | Rerun the Streamlit application to redraw dashboard views and refresh assistant context. |

If sources change during ingestion or analysis, the refresh is rejected and can be retried. If a refresh fails, the application warns that the displayed results may be stale, disables chat and new documentation generation, and requires a manual retry. Output files are written separately, so this workflow is not a fully transactional update across all files.

---

## Project Health Score Calculation

The overall health score is calculated using three indicators:

| Indicator | Weight | Calculation |
|---|---:|---|
| Scope clarity (S) | 20% | Percentage of populated scope fields: goals, deliverables, milestones, responsibilities |
| Timeline risk (T) | 40% | Starts at 100; deducts 15 per high, 8 per medium, and 3 per low risk |
| Blocker load (B) | 40% | Starts at 100; deducts 12 per active blocker |

```text
S = round(100 * populated_scope_fields / 4)
T = max(0, 100 - 15*high_risks - 8*medium_risks - 3*low_risks)
B = max(0, 100 - 12*active_blockers)
Overall Health = round(0.20*S + 0.40*T + 0.40*B)
```

Unknown risk severity values use the medium-risk deduction in the scoring implementation.

| Score | Classification |
|---|---|
| 70–100 | Healthy |
| 40–69 | At Risk |
| 0–39 | Critical |

For example, with all four scope fields populated, three high risks, two medium risks, one low risk, and three active blockers, the health score is 60/100. If subsequent project updates reduce this to one high risk, one medium risk, one low risk, and one blocker, the score improves to 85/100. These examples assume the agents extract the stated counts; actual document analysis may differ.

---

## Project Structure

```text
Project-Intelligence-and-Risk-Advisor-v2/
│
├── .streamlit/
│   └── config.toml
├── data/
│   └── raw/                      # Local project documents (runtime)
├── chroma_db/                     # Persistent vector database (runtime)
├── src/
│   ├── ingestion/
│   │   ├── loaders.py             # Multi-format text extraction
│   │   └── manifest.py            # File fingerprints and ingestion tracking
│   ├── rag/
│   │   ├── chunking.py
│   │   ├── embeddings.py
│   │   └── vector_store.py
│   ├── llm/
│   │   └── client.py              # LLM provider fallback
│   ├── agents/
│   │   ├── base_agent.py
│   │   ├── config.py
│   │   ├── scope_agent.py
│   │   ├── risk_agent.py
│   │   ├── blocker_agent.py
│   │   └── doc_gen_agent.py
│   ├── schemas.py
│   ├── live_update.py             # Live refresh orchestration
│   ├── health_score.py
│   ├── health_history.py
│   ├── risk_matrix.py
│   ├── insights_store.py
│   ├── chat_agent.py
│   ├── doc_export.py
│   ├── main.py
│   ├── run_agents.py
│   └── test_pipeline.py
├── output/                       # Generated local state (runtime)
│   ├── insights/
│   ├── ingestion_manifest.json
│   ├── last_batch.json
│   └── health_history.json
├── app.py
├── .gitignore
├── requirements.txt
├── LICENSE
└── README.md
```

The live-update implementation package also includes an optional `tests/test_live_update.py` file and `LIVE_UPDATE_GUIDE.md`. Runtime directories and generated files are created as needed and should not be committed. The repository's existing Agile, defect tracker, and unit test plan spreadsheets are reference templates; Excel ingestion is not currently supported.

---

## Installation and Setup

### Prerequisites
- Python (3.10 or newer required by the code's type syntax; Python 3.11 is a suggested starting point for dependency compatibility)
- Git
- Internet connection for model downloads and LLM APIs
- API credentials for at least one supported LLM provider

### 1. Clone the Repository

```bash
git clone https://github.com/Srinivas25046/Project-Intelligence-and-Risk-Advisor-v2.git
cd Project-Intelligence-and-Risk-Advisor-v2
```

### 2. Create a Virtual Environment

**Windows (PowerShell):**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**Linux / macOS:**

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

The live dashboard uses the existing Streamlit 1.38.0 dependency and does not require an additional file-monitoring library or background task service.

### 4. Configure API Credentials

Create a `.env` file in the repository root and add credentials for the providers you intend to use.

```dotenv
GEMINI_API_KEY=your_gemini_api_key
GROQ_API_KEY=your_groq_api_key
CLOUDFLARE_API_TOKEN=your_cloudflare_api_token
CLOUDFLARE_ACCOUNT_ID=your_cloudflare_account_id
```

Replace the placeholders with your actual credentials. Configuring multiple providers enables fallback if one provider is unavailable. Provider model identifiers and fallback priorities are configured in `src/llm/client.py` and `src/agents/config.py` respectively.

**Security:** Never commit API keys or other secrets to GitHub. Keep `.env`, private project documents, vector data, and generated reports out of version control. Retrieved project content is sent to the configured LLM providers for analysis; use only documents you are authorized to process this way.

### 5. Run the Application

```bash
streamlit run app.py
```

Open the local URL displayed in the terminal.

---

## How to Use

### Initial Project Analysis

1. Launch the Streamlit application.
2. Upload project documents (PDF, DOCX, CSV, or TXT).
3. Click **Run Full Analysis**.
4. Review the project health score and explore the scope, risks, risk matrix, blockers, and action items.
5. Generate and export documentation as needed, or ask questions through the conversational assistant.

**Important:** Initial analysis replaces the previous raw source set, rebuilds the vector collection, and starts a new health history after successful analysis. Back up any existing project documents and reports first.

### Automatic Live Updates

1. After initial analysis, keep **Live dashboard updates** enabled.
2. Use **Add or Replace Documents** to upload a new or revised source document.
3. Click **Save Uploaded Documents**. An upload with the same filename replaces the existing document; a different filename adds a new document.
4. Alternatively, add, modify, or delete supported files directly in the server's `data/raw/` directory.
5. The app detects source changes during polling, performs the refresh workflow, and redraws the dashboard automatically after successful analysis.
6. Check the last successful refresh timestamp, health score change, and health trend chart.

### Manual Refresh and Recovery

1. Disable **Live dashboard updates** if automatic analysis is not desired.
2. Save updated project documents or edit the server-side source folder.
3. Click **Refresh Insights Now** to process pending changes.
4. If a refresh fails, resolve the document or API issue and click **Refresh Insights Now** to retry. A retry after an analysis failure rebuilds the index.
5. Regenerate project documentation when needed after a successful refresh.

No-change refreshes do not invoke the extraction agents or create additional health history entries. Removing all supported source documents results in an error rather than a fabricated health score.

---

## Testing the Live Dashboard

The following scenario can be demonstrated using fictional meeting minutes and dated status reports:

| Scenario | Test action | Expected behavior |
|---|---|---|
| Initial analysis | Upload meeting documents containing six risks and three blockers | Baseline health around 60 if extraction matches the scoring example |
| Risk resolution | Replace meeting minutes with a later update resolving several risks and blockers | Automatic refresh; health can improve to around 85 |
| New issue | Add emergency meeting minutes describing new risks and blockers | Updated risk matrix, action items, and health score |
| Document deletion | Remove the emergency meeting file from `data/raw/` | Removed source chunks are excluded from subsequent analysis |
| Manual refresh | Disable live updates, save a revised meeting document, and click refresh | Analysis starts on manual request |
| Unchanged sources | Leave the dashboard running without changes | No additional extraction-agent calls or health history entries |
| Failure and recovery | Add a document with no extractable text, then remove it and manually retry | Stale-data warning followed by recovery on a successful retry |

Exact risk counts and scores depend on LLM extraction. Deleting a source document removes its evidence; it does not establish that an actual project risk has been resolved.

If you copied the optional live-update test suite into the repository, run its mocked orchestration tests with:

```bash
python -m unittest discover -s tests -p test_live_update.py -v
```

The test suite is intended to verify change detection and refresh orchestration, not live provider accuracy or browser-level integration. Full end-to-end testing with actual embeddings, ChromaDB, Streamlit, and configured LLM APIs is still necessary.

---

## Command-Line Execution

The repository includes command-line entry points for individual components.

```bash
# Document ingestion (place source documents in data/raw first)
python -m src.main

# Run analysis agents
python -m src.run_agents

# Calculate project health
python -m src.health_score

# Start the conversational assistant
python -m src.chat_agent
```

Run these commands from the project root in the indicated order when using the standalone workflow. Do not run the CLI ingestion or agent scripts concurrently with the live dashboard: they share local storage and do not follow the complete live-refresh workflow.

---

## Use Cases

- Software development and Agile project management
- Enterprise project planning
- Scope and requirement analysis
- Risk identification and mitigation
- Defect and blocker tracking
- Continuous project status monitoring
- Meeting-note and action-item consolidation
- Comparing project health across successive delivery reviews

---

## Design Principles

- **Context-grounded analysis:** Use retrieved project evidence to support AI-generated insights.
- **Modular architecture:** Separate ingestion, retrieval, LLM integration, agents, scoring, refresh orchestration, and presentation.
- **Provider resilience:** Support multiple LLM services.
- **Explainable scoring:** Use explicit logic for project health calculations.
- **Incremental processing:** Avoid re-embedding unchanged documents during normal refreshes.
- **Change-driven analysis:** Trigger extraction only when sources change or recovery requires reanalysis.
- **Actionable outputs:** Convert unstructured information into structured project-management artifacts.
- **Data freshness awareness:** Indicate pending changes and failed refreshes instead of silently presenting stale information as current.

---

## Limitations

- AI-generated findings may contain errors and require human review. The quality of the analysis depends on the completeness, accuracy, and recency of the documents.
- Semantic retrieval may miss relevant information, and JSON object validation does not ensure that all required fields are present or accurate.
- LLM services may be affected by API quotas, connectivity, or provider and model availability.
- The health score depends on the implemented heuristic and extracted indicators; it is not a trained statistical risk prediction model.
- Live monitoring runs while an active Streamlit session is open. It monitors the server's source directory, not arbitrary files on a remote user's device or external project-management platforms.
- The current implementation is intended for a single active project session. Storage is shared locally; authentication and multi-user project isolation are not implemented.
- Refresh results are stored in separate JSON files, not a cross-file transaction. Failures during persistence may require recovery; session-based failure and freshness state is not durable across restarts.
- Health history records analysis runs and time-of-day timestamps, rather than full week-by-week risk histories.
- Scanned PDFs without extractable text, DOCX table content, and native Excel uploads are not supported by the current ingestion workflow.
- The application supports project-management decisions but does not replace professional judgment.

---

## Future Enhancements

The **Live Project Risk Dashboard** has been implemented in the current version. The following enhancements remain planned:

| Enhancement | Planned functionality |
|---|---|
| Evidence-backed risk detection | Attach verified source file and page, section, or row details to each risk. |
| Schedule and dependency risk prediction | Identify tasks that depend on unfinished work and assess potential schedule effects. |
| Improved agent coordination | Define clearer responsibilities, consistent output schemas, and structured communication between agents. |
| Historical project intelligence | Track health indicators and unresolved risks over time, including dated week-by-week changes beyond current run-level history. |
| Authentication and access control | Restrict project information to authorized users and introduce suitable role-based permissions and project isolation. |
| GitHub and Jira integrations | Retrieve issues, pull requests, sprint information, blockers, and other telemetry through APIs and normalize them into the existing ingestion and retrieval pipeline. |
| Automated report scheduling | Generate and deliver reports at configured intervals. |
| Agent evaluation and accuracy benchmarks | Evaluate extraction quality, grounding, and consistency. |
| Additional document formats | Extend ingestion to native Excel files, scanned documents, and enterprise knowledge sources. |

These are potential enhancements, not claims about existing functionality.

---

## License

This project is licensed under the [MIT License](LICENSE).
