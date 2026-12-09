# Agentic AI SQL Data Analyst

An AI-powered Text-to-SQL application that converts natural-language questions into SQL, validates queries, requests human approval, and executes them against a read-only database. Built with **LangGraph, Groq, SQLite, SQLGlot, and Streamlit**.

<!-- Add your deployed app URL here: [Live Demo](https://YOUR-APP.streamlit.app) -->

## Overview

The application enables users to analyze structured data without writing SQL manually. Unlike a basic Text-to-SQL chatbot, it uses a controlled LangGraph workflow with schema discovery, structured LLM output, automatic query correction, deterministic SQL guardrails, and human-in-the-loop approval.

The interface also supports database schema exploration, primary-key and foreign-key questions, and general SQL conversations without requiring analytical query execution.

## Features

- **Natural-language to SQL:** Generate SQLite queries using Groq's `openai/gpt-oss-120b` model and the authorized database schema.
- **Agentic workflow:** Use LangGraph state, conditional routing, error feedback, and bounded retries to repair invalid queries.
- **SQL guardrails:** Validate SQL with SQLGlot, enforce table/column policies and function restrictions, and execute through a read-only SQLite connection.
- **Human-in-the-loop:** Approve, edit, or reject proposed SQL. Edited queries are revalidated and require fresh approval.
- **Database explorer:** Inspect available tables, columns, primary keys, foreign keys, and sample rows.
- **Source attribution:** Identify tables referenced by executed SQL and link to the original dataset.
- **Execution insights:** Display query results, execution time, row counts, and generation attempts; export results as CSV.
- **Conversational routing:** Handle greetings, SQL concepts, metadata questions, and clarification requests.

## Architecture

```mermaid
flowchart TD
    A[User question] --> B[Input guardrails]
    B --> C[Authorized schema discovery]
    C --> D[Groq intent routing and SQL generation]
    D -->|Conversation or metadata| M[Direct answer]
    D -->|Clarify or refuse| N[End]
    D -->|SQL query| E[SQL validation and preflight]
    E -->|Invalid| F{Retries remaining?}
    F -->|Yes| D
    F -->|No| N
    E -->|Valid| G[Human approval]
    G -->|Edit| E
    G -->|Reject| N
    G -->|Approve| H[Secure read-only execution]
    H -->|Error| F
    H -->|Success| I[Answer generation]
    I --> J[Results and source tables]
    M --> N
    J --> N
```

The LLM proposes SQL, but deterministic graph routing and database controls govern execution. Human approval alone cannot override the SQL security policy.

## Technology Stack

| Component | Technology |
| --- | --- |
| Language | Python |
| Agent orchestration | LangGraph |
| LLM integration | LangChain, LangChain-Groq |
| LLM | Groq — GPT-OSS 120B |
| Database | SQLite, Chinook sample database |
| SQL parsing and validation | SQLGlot |
| Structured output | Pydantic |
| Web interface | Streamlit, Pandas |
| Dependency management | uv |
| Hosting | Streamlit Community Cloud |

## Project Structure

```text
.
├── app.py                     # Streamlit interface
├── sql_backend/
│   ├── __init__.py
│   ├── config.py               # Database path, permissions and limits
│   ├── connection.py           # Read-only SQLite connection
│   ├── guardrails.py           # SQL AST validation and authorization
│   ├── tools.py                # Schema discovery and SQL execution
│   ├── model.py                # Groq model and structured output
│   ├── prompts.py              # LLM instructions
│   ├── state.py                # Agent state and output schemas
│   ├── nodes.py                # Workflow node implementations
│   └── graph.py                # Graph construction and routing
├── data/
│   └── Chinook.db
├── pyproject.toml
├── uv.lock
├── .gitignore
└── README.md
```

The original Jupyter notebook may also be retained for development and experimentation.

## Getting Started

### 1. Clone the repository

Clone this repository using its GitHub **Code** button, then open the project directory in your terminal.

### 2. Install dependencies

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) if needed, then run:

```bash
uv sync
```

### 3. Configure Groq

Generate an API key at the [Groq Console](https://console.groq.com/keys).

Create a `.env` file in the project root:

```dotenv
GROQ_API_KEY=your_groq_api_key
```

Never commit this file or your API key to GitHub.

### 4. Prepare the database

The application expects `data/Chinook.db`. If it is not already present, download the sample database:

```bash
mkdir -p data
curl -L --fail https://storage.googleapis.com/benchmarks-artifacts/chinook/Chinook.db -o data/Chinook.db
```

### 5. Run the application

```bash
uv run streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501).

## How to Use

1. Explore the available database tables in the sidebar.
2. Enter a natural-language question.
3. Review the generated SQL and its referenced tables.
4. Approve the query, submit an edit for revalidation, or reject it.
5. Inspect the answer, result table, executed SQL, and source information.
6. Download query results as CSV if needed.

Metadata and conversational questions can be answered without analytical SQL execution.

### Example Questions

| Question | Expected workflow |
| --- | --- |
| Which genre generates the highest revenue? | SQL generation and approval |
| Find the top 5 artists by total sales. | SQL generation and approval |
| Calculate monthly revenue for 2013. | SQL generation and approval |
| Which album contains the most tracks? | SQL generation and approval |
| Give all primary keys in all tables. | Schema-based response |
| Explain SQL JOIN. | Conversational response |
| Delete all records from Artist. | Blocked by security policy |

## Database

The application uses [Chinook](https://github.com/lerocha/chinook-database), a sample database representing a digital media store.

Its 11 tables are `Album`, `Artist`, `Customer`, `Employee`, `Genre`, `Invoice`, `InvoiceLine`, `MediaType`, `Playlist`, `PlaylistTrack`, and `Track`. Available tables and columns are controlled by `sql_backend/config.py`.

[Download the sample SQLite database](https://storage.googleapis.com/benchmarks-artifacts/chinook/Chinook.db).

## Security and Reliability

| Layer | Control |
| --- | --- |
| Input | Request length and basic input validation |
| SQL parsing | Single-statement, SELECT-only AST validation |
| Authorization | SQLite authorizer and configurable access policy |
| Execution | Read-only connection, query time budget, row and result-size limits |
| Approval | LangGraph interrupts and query revalidation after edits |
| Recovery | Bounded SQL correction attempts and API error handling |
| Session state | Per-session in-memory checkpoints for the web demo |

The SQL security boundary is enforced independently of the LLM. Prompts and human review supplement, rather than replace, database-level restrictions.

## Deployment

1. Push the project to GitHub, including `app.py`, `sql_backend/`, `data/Chinook.db`, `pyproject.toml`, and `uv.lock`.
2. Open [Streamlit Community Cloud](https://share.streamlit.io/) and create an app from the repository.
3. Select the deployment branch and set the main file path to `app.py`.
4. In the app's advanced settings, select the Python version matching your local environment and add this secret:

   ```toml
   GROQ_API_KEY = "your_groq_api_key"
   ```

5. Deploy and test the application. Subsequent pushes to the connected GitHub branch automatically update the hosted app.

If Groq returns HTTP 429, check the [rate-limit dashboard](https://console.groq.com/settings/limits). Rebooting Streamlit does not reset Groq quotas.

## Limitations and Future Improvements

This application is a portfolio-oriented demonstration using a public sample database, not an enterprise multi-user deployment. In-memory checkpoints do not survive server restarts, and the web user acts as their own query reviewer. Public usage shares the configured Groq API quota, and LLM-generated summaries may be inaccurate.

Potential improvements include authenticated reviewer roles, persistent checkpoints, request quotas, PostgreSQL integration, and automated security and integration testing.

## Author

**Nandyala Anvesh Reddy**  
[GitHub](https://github.com/Anvesh-Nandyala)

## References

- [LangGraph SQL Agent Tutorial](https://docs.langchain.com/oss/python/langgraph/sql-agent)
- [Groq Documentation](https://console.groq.com/docs/overview)
- [SQLGlot](https://github.com/tobymao/sqlglot)
- [Chinook Database](https://github.com/lerocha/chinook-database)
- [Streamlit Documentation](https://docs.streamlit.io/)
