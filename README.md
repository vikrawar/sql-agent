# SQL Agent

A natural language interface for SQLite databases. Built with FastAPI and Groq, the app translates analytical questions into SQL and executes them directly against a real SQLite database using Python's built-in `sqlite3` module.

Core flow:

1. Ask a question in natural language.
2. LLM generates one SQL statement.
3. Backend executes SQL.
4. If execution fails, backend sends SQL + DB error back to the LLM.
5. Retry until success or max attempts reached.
6. Return result as a table payload (`columns` + `rows`).

Because the app actively runs generated SQL, use it with sandbox/test data.

## Project Structure

```text
.
├── app/
│   ├── agent.py       # NL -> SQL generation + retry loop
│   ├── config.py      # Environment and app configuration
│   ├── database.py    # sqlite3 bootstrap/introspection/execution helpers
│   ├── main.py        # FastAPI application and routes
│   └── schemas.py     # Pydantic models for request/response
├── data/              # SQLite database and seed files
├── static/            # Frontend assets (JS, CSS)
├── templates/         # HTML templates
├── environment.yml    # Conda dependencies
└── requirements.txt   # Pip dependencies
```

## Setup

### 1. Environment Variables

Copy the example environment file and add your Groq API key:

```bash
cp .env.example .env
```

### 2. Installation

You can install the dependencies using either Conda (recommended) or Pip.

#### Option A: Conda (Recommended)

```bash
conda env create -f environment.yml
conda activate sql-agent
```

#### Option B: Pip

*Requires Python 3.10 or higher.*

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Running the Application

Start the FastAPI development server:

```bash
uvicorn app.main:app --reload

### 4. Key Environment Variables

- `GROQ_API_KEY` (required): your Groq API key.
- `GROQ_MODEL` (optional): model name. Default: `llama-3.3-70b-versatile`.
- `DATABASE_PATH` (optional): path to sqlite file. Default: `data/demo.sqlite3`.
- `SQL_MAX_RETRIES` (optional): retries after first attempt. Default: `3` (total attempts = `4`).
```

## Endpoints

- `GET /` - Renders the single-page UI shell.
- `POST /api/query` - Accepts `{"question": "..."}`. Translates natural language to SQL, executes it, retries on DB errors, and returns rows or status.
