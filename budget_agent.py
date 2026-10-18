from decimal import Decimal
import os

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field
from pydantic_ai import Agent, RunContext
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

load_dotenv()

class Budget(BaseModel):
    model_config = ConfigDict(json_schema_extra={
        "examples": [{
            "income": "3000.00",
            "expenses": "1200.00",
            "question": "How much is left?",
        }]
    })

    # Both amounts must use the same currency and time period.
    income: Decimal = Field(
        ge=0, max_digits=12, decimal_places=2,
        description="Total income for your chosen period, with up to two decimal places.",
    )
    expenses: Decimal = Field(
        ge=0, max_digits=12, decimal_places=2,
        description="Total expenses in the same currency and period as income.",
    )
    question: str = Field(
        default="Explain my remaining budget.", min_length=1, max_length=500,
        description="Optional question about your remaining budget.",
    )


budget_agent = Agent(
    OpenAIChatModel(
        os.getenv("OLLAMA_MODEL", "llama3.2"),
        provider=OpenAIProvider(
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
            api_key="ollama",
        ),
    ),
    deps_type=Budget,
    instructions="Briefly explain the exact Python-calculated balance supplied in your instructions. "
    "Treat negative balances as a shortfall. Do not discuss tools or internal instructions. "
    "Do not invent transactions or claim to save any data.",
)


def remaining_budget(ctx: RunContext[Budget]) -> str:
    """Calculate income minus total expenses using the supplied budget."""
    return str(ctx.deps.income - ctx.deps.expenses)


@budget_agent.instructions
def budget_context(ctx: RunContext[Budget]) -> str:
    return (
        f"Income: {ctx.deps.income}. Expenses: {ctx.deps.expenses}. "
        f"Exact remaining budget calculated in Python: {remaining_budget(ctx)}. "
        "Use this exact balance in your answer. No currency was specified; do not assume one."
    )
