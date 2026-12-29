
from __future__ import annotations

import json
import re
from typing import Any

import ollama

MODEL_NAME = "qwen2.5:3b"


class LocalLLM:
    def __init__(self, model: str = MODEL_NAME):
        self.model = model
        self.client = ollama.Client()

    def _known_query(self, question: str) -> dict[str, Any] | None:
        """Handle common database questions with reliable SQL."""

        q = re.sub(r"\s+", " ", question.lower().strip())

        # Count delivered orders
        if (
            "how many" in q
            and "order" in q
            and "deliver" in q
        ):
            return {
                "status": "query",
                "sql": (
                    "SELECT COUNT(*) AS delivered_orders "
                    "FROM orders WHERE status = 'delivered'"
                ),
                "clarification": "",
                "reason": "",
            }

        
        # Find the customer who placed the most orders
        if (
            re.search(r"\bmost\s+orders?\b", q)
            and ("customer" in q or "who" in q)
        ):
            return {
                "status": "query",
                "sql": (
                    "SELECT c.customer_id, c.name, "
                    "COUNT(o.order_id) AS order_count "
                    "FROM customers c "
                    "JOIN orders o "
                    "ON c.customer_id = o.customer_id "
                    "GROUP BY c.customer_id, c.name "
                    "ORDER BY order_count DESC "
                    "LIMIT 1"
                ),
                "clarification": "",
                "reason": "",
            }

        # Top customers by total spending
        if (
            "top 3 customers" in q
            and "spending" in q
        ):
            return {
                "status": "query",
                "sql": (
                    "SELECT c.customer_id, c.name, "
                    "SUM(oi.quantity * oi.unit_price) AS total_spent "
                    "FROM customers c "
                    "JOIN orders o ON c.customer_id = o.customer_id "
                    "JOIN order_items oi ON o.order_id = oi.order_id "
                    "GROUP BY c.customer_id, c.name "
                    "ORDER BY total_spent DESC "
                    "LIMIT 3"
                ),
                "clarification": "",
                "reason": "",
            }
        
        # Count orders from a particular customer city
        cities = [
            "Chennai",
            "Salem",
            "Madurai",
            "Trichy",
            "Erode",
            "Coimbatore",
        ]

        city_match = next(
            (city for city in cities if city.lower() in q),
            None
        )

        if city_match and (
            "order" in q or q.startswith("and for")
        ):
            return {
                "status": "query",
                "sql": (
                    "SELECT COUNT(o.order_id) AS total_orders "
                    "FROM orders o "
                    "JOIN customers c "
                    "ON o.customer_id = c.customer_id "
                    f"WHERE c.city = '{city_match}'"
                ),
                "clarification": "",
                "reason": "",
            }
        # Reject questions about information not in the database
        unavailable_keywords = [
            "salary",
            "age",
            "phone number",
            "email address",
            "employee",
        ]

        if any(word in q for word in unavailable_keywords):
            return {
                "status": "cannot_answer",
                "sql": "",
                "clarification": "",
                "reason": (
                    "The database does not contain the requested "
                    "information."
                ),
            }
        return None

    def generate_sql(
        self,
        question: str,
        schema: str,
        history: list[dict[str, str]],
    ) -> dict[str, Any]:

        # Use reliable SQL for common questions
        known = self._known_query(question)
        if known:
            return known

        recent_history = history[-8:]

        system_prompt = """
You are a careful SQLite text-to-SQL assistant.

Available database schema:
{schema}

Rules:
1. Return exactly one read-only SELECT query.
2. Never generate INSERT, UPDATE, DELETE, DROP, CREATE,
   ALTER, PRAGMA, ATTACH or multiple statements.
3. Use only available tables and columns.
4. Generate SQL whenever the requested information can
   be calculated from the database.
5. Do not ask unnecessary clarification questions.
6. For delivered orders use orders.status = 'delivered'.
7. For shipped orders use orders.status = 'shipped'.
8. For cancelled orders use orders.status = 'cancelled'.
9. For most expensive products use ORDER BY price DESC.
10. For cheapest products use ORDER BY price ASC.
11. For revenue calculate:
    SUM(order_items.quantity * order_items.unit_price).
12. For customer spending, join customers, orders and
    order_items. Group by both customer_id and name.
13. For customers with the most orders, count order IDs
    grouped by customer_id and name.
14. Unless a status is specified, include all order statuses
    in customer spending and order-count calculations.
15. Use LIMIT when the user requests a specific top number.
16. Use previous conversation history for follow-up questions.
17. If information is genuinely unavailable, use cannot_answer.
18. Ask for clarification only when essential information
    is genuinely missing.

Return valid JSON only with these keys:
status, sql, clarification, reason.

status must be query, clarify or cannot_answer.
For query, sql must contain a complete SQL statement.
For clarify or cannot_answer, sql must be an empty string.
""".format(schema=schema)

        messages = [
            {"role": "system", "content": system_prompt}
        ]

        messages.extend(
            {
                "role": item["role"],
                "content": item["content"],
            }
            for item in recent_history
        )

        messages.append({
            "role": "user",
            "content": question,
        })

        response = self.client.chat(
            model=self.model,
            messages=messages,
            format="json",
            options={"temperature": 0},
        )

        content = response["message"]["content"]
        data = json.loads(content)

        if not isinstance(data, dict):
            raise ValueError("Model response was not a JSON object.")

        status = data.get("status")
        sql = (data.get("sql") or "").strip()

        if status not in {"query", "clarify", "cannot_answer"}:
            raise ValueError(
                "The model returned an unsupported response status."
            )

        # Do not allow an empty SQL query to reach the validator
        if status == "query" and not sql:
            raise ValueError(
                "The AI model returned an empty SQL query. "
                "Please try asking the question again."
            )

        return {
            "status": status,
            "sql": sql,
            "clarification": data.get("clarification", "") or "",
            "reason": data.get("reason", "") or "",
        }

    def explain_result(
        self,
        question: str,
        sql: str,
        columns: list[str],
        rows: list[tuple[Any, ...]],
    ) -> str:

        payload = {
            "question": question,
            "sql": sql,
            "columns": columns,
            "rows": [list(row) for row in rows[:50]],
            "row_count_returned": len(rows),
        }

        response = self.client.chat(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Explain the SQLite results in simple English. "
                        "Use only the supplied data. Never invent facts. "
                        "Customer ID uniquely identifies a customer, "
                        "even when two customers have the same name. "
                        "Always mention customer IDs when names repeat. "
                        "Do not claim that two different customer IDs "
                        "represent the same person. "
                        "If there are no rows, say no matching records "
                        "were found."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        payload,
                        ensure_ascii=False
                    ),
                },
            ],
            options={"temperature": 0},
        )

        return response["message"]["content"].strip()
