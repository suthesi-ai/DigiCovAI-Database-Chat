# DigiCovAI – Chat with a Database

A beginner-friendly command-line application that uses a local Ollama model (`qwen2.5:3b`) to translate natural-language questions into read-only SQLite queries and explain the results.

## Demo Video

Watch the DigiCovAI project demonstration:

[Click here to watch the demo video](https://drive.google.com/uc?id=1daXF13WZQYUySIK98oaML3AjOdJKKbpz&export=download)

## Requirements

- Python 3.12
- Ollama installed and running
- `qwen2.5:3b` pulled locally

No OpenAI, Gemini, Claude, or hosted AI API is used by this application.

## 1. Install Ollama and the model

Install Ollama from https://ollama.com/download, then run:

```bash
ollama pull qwen2.5:3b
ollama list
```

Make sure the Ollama service is running before starting the application.

## 2. Create a virtual environment

From the project root:

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### macOS / Linux

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 3. Create the SQLite database

```bash
python main.py --init-db
```

This imports the supplied `data/shop.sql` into `data/shop.db`.

For safety, the command refuses to overwrite an existing database.

## 4. Start chatting

```bash
python main.py
```

Example questions:

- How many orders are there?
- How many customers are from Chennai?
- Show the products in the Accessories category.
- How many orders came from Coimbatore?
- Which orders are cancelled?

Follow-up example:

```text
You: How many orders are there?
You: And for Coimbatore?
```

Type `exit` or `quit` to close the application.

## 5. Run tests

```bash
python -m unittest discover -s tests -v
```

## Security design

- The source SQL file is used only during explicit database initialization.
- Normal question answering opens SQLite with `mode=ro`.
- `PRAGMA query_only=ON` is enabled on the query connection.
- A Python SQL policy accepts only `SELECT` or `WITH` statements and rejects multiple statements and common write/administrative keywords.
- SQLite's authorizer independently denies all actions except SELECT-related operations, and restricts table reads to the four shop tables.
- SQLite's `execute()` API rejects multiple SQL statements.
- A progress handler interrupts queries that run for too long.
- The application does not execute model-generated SQL until validation passes.

The validator is defense in depth, not a general-purpose SQL firewall. Keep SQLite and Python updated, and do not expose this CLI as a public service.

## Project structure

```text
DigiCovAI-Database-Chat/
├── data/
│   ├── shop.sql
│   └── shop.db
├── src/
│   ├── __init__.py
│   ├── database.py
│   ├── llm.py
│   ├── sql_validator.py
│   └── chat.py
├── tests/
│   └── test_sql_validator.py
├── main.py
├── requirements.txt
└── README.md
```

## Troubleshooting

- `ollama: command not found`: install Ollama and reopen your terminal.
- Model not found: run `ollama pull qwen2.5:3b`.
- Connection refused: start the Ollama application/service.
- Database not found: run `python main.py --init-db`.
- Database already exists: initialization intentionally will not overwrite it. Back up the database and remove/rename it yourself before rebuilding.