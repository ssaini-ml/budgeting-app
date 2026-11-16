import os

from fastapi import FastAPI, HTTPException
from pydantic_ai.exceptions import ModelAPIError

from budget_agent import Budget, budget_agent

from accounts import router as accounts_router

app = FastAPI(
    title="Budgeting App — Lesson 1",
    description=f"""
Enter your income, expenses, and a question using **POST /budget**.
Click the green endpoint row to expand it, select **Try it out**, edit the
example JSON, then select **Execute**. Read the answer under **Response body**.

**Start the app and Ollama**

With Docker running, run this command from the project folder containing `compose.yaml`:

```bash
docker compose up --build -d
```

**Send input from a terminal**

```bash
curl --fail-with-body --max-time 300 http://localhost:{os.getenv("API_PORT", "8000")}/budget -H 'Content-Type: application/json' -d '{{"income":"3000.00","expenses":"1200.00","question":"How much is left?"}}'
```

**Stop the app and Ollama**

```bash
docker compose down
```

See `README.md` for prerequisites, `.env` settings, and troubleshooting.
""",
)

app.include_router(accounts_router)

@app.post("/budget", summary="Explain your remaining budget")
async def explain_budget(budget: Budget) -> dict[str, str]:
    """Submit income and expenses for the same period and currency.

    The question is optional. The response contains a `reply` explaining your balance.
    """
    try:
        result = await budget_agent.run(budget.question, deps=budget)
    except ModelAPIError as exc:
        raise HTTPException(503, "Local Ollama unavailable. Check that Ollama is running, the model is pulled, and OLLAMA_BASE_URL is reachable.") from exc
    return {"reply": result.output}
