import os
from typing import Literal

import psycopg
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("waterway")

PRICES = {
    "Express Clean": (11, 25),
    "Hot Wax Express": (17, 35),
    "Ceramic Express": (25, 45),
    "Interior Clean": (30, 55),
    "The Whole Thing": (45, 75),
}

Package = Literal["Express Clean", "Hot Wax Express", "Ceramic Express", "Interior Clean", "The Whole Thing"]
Plan = Literal["single", "monthly", "yearly", "gift 1 month", "gift 3 months"]


@mcp.tool()
def price(package: Package, plan: Plan) -> int:
    """Get the exact price of a wash package for a plan. Use this for every price instead of doing math yourself."""
    single, monthly = PRICES[package]
    if plan == "single":
        return single
    if plan == "monthly":
        return monthly
    if plan == "yearly":
        return monthly * 10
    if plan == "gift 1 month":
        return monthly
    if plan == "gift 3 months":
        return monthly * 3


@mcp.tool()
def most_asked(days: int = 7, limit: int = 5) -> list[str]:
    """List the questions customers asked most in the last few days, with how many times each was asked."""
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        rows = conn.execute(
            """
            SELECT lower(trim(question)), COUNT(*) AS times
            FROM chats
            WHERE created_at > now() - %s * interval '1 day'
            GROUP BY lower(trim(question))
            ORDER BY times DESC
            LIMIT %s
            """,
            (days, limit),
        ).fetchall()
    return [f"{question} ({times} times)" for question, times in rows]


mcp.run()
