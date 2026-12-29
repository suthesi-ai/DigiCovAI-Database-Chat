from __future__ import annotations

from pathlib import Path

from .database import execute_read_only, get_schema
from .llm import LocalLLM
from .sql_validator import SQLValidationError, validate_sql


def format_table(columns: list[str], rows: list[tuple]) -> str:
    if not rows:
        return "(no rows)"
    values = [[str(value) if value is not None else "NULL" for value in row]
              for row in rows]
    widths = [
        min(36, max(len(str(columns[i])), *(len(row[i]) for row in values)))
        for i in range(len(columns))
    ]

    def fit(value: str, width: int) -> str:
        return value if len(value) <= width else value[:width - 1] + "…"

    header = " | ".join(fit(str(name), widths[i]).ljust(widths[i])
                        for i, name in enumerate(columns))
    divider = "-+-".join("-" * width for width in widths)
    body = [
        " | ".join(fit(row[i], widths[i]).ljust(widths[i])
                   for i in range(len(columns)))
        for row in values
    ]
    return "\n".join([header, divider, *body])


def run_chat(db_path: str | Path) -> None:
    if not Path(db_path).exists():
        raise FileNotFoundError(
            f"Database not found: {db_path}. Run `python main.py --init-db` first."
        )

    schema = get_schema(db_path)
    llm = LocalLLM()
    history: list[dict[str, str]] = []

    print("\n" + "=" * 58)
    print(" DigiCovAI | Chat with a Database")
    print(" Ask questions about customers, products, orders and items.")
    print(" Type 'exit' or 'quit' to stop.")
    print("=" * 58)

    while True:
        try:
            question = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if question.lower() in {"exit", "quit"}:
            print("Goodbye!")
            break
        if not question:
            continue

        try:
            decision = llm.generate_sql(question, schema, history)
            if decision["status"] == "clarify":
                message = decision["clarification"] or "Could you clarify your question?"
                print(f"\nDigiCovAI: {message}")
                history.extend([
                    {"role": "user", "content": question},
                    {"role": "assistant", "content": message},
                ])
                continue

            if decision["status"] == "cannot_answer":
                message = decision["reason"] or (
                    "The database does not contain the information needed to answer that."
                )
                print(f"\nDigiCovAI: {message}")
                history.extend([
                    {"role": "user", "content": question},
                    {"role": "assistant", "content": message},
                ])
                continue

            sql = validate_sql(decision["sql"])
            columns, rows = execute_read_only(db_path, sql)
            print("\nGenerated SQL:")
            print(sql)
            print("\nQuery results:")
            print(format_table(columns, rows))
            explanation = llm.explain_result(question, sql, columns, rows)
            print(f"\nAnswer: {explanation}")

            history.extend([
                {"role": "user", "content": question},
                {"role": "assistant", "content": (
                    f"SQL: {sql}\nResult columns: {columns}\n"
                    f"Result rows: {rows[:50]}\nAnswer: {explanation}"
                )},
            ])
            history = history[-16:]

        except SQLValidationError as exc:
            print(f"\nSQL validation error: {exc}")
            print("The generated query was not executed.")
        except Exception as exc:
            print(f"\nError: {exc}")
            print("Please check that Ollama is running and the model is installed.")
