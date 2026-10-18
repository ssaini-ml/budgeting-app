# Budgeting App

A FastAPI backend that calculates income minus expenses in Python and uses a
local Ollama model to explain the balance. Budget data is not saved.

## Run everything with Docker

### 1. Prerequisites

- Install [Docker Desktop](https://www.docker.com/products/docker-desktop/)
  and start it. On Linux, Docker Engine with the Compose plugin also works.
- Install Git to clone the repository, or download and extract its ZIP from GitHub.
- Have internet access for the first image and model downloads, and enough free
  disk space for the images plus the roughly 2 GB `llama3.2:3b` model. The Ollama
  image can also be several GB; allow time for both downloads and room for the
  extracted images.
- Keep port `8001` available. Stop any earlier Uvicorn instance with `Ctrl+C`.
- Run the commands below from the project directory containing `compose.yaml`.

You do not need to install Python or Ollama on your host for this Docker setup.
Ollama is installed through its official Docker image; Python packages are
installed from `requirements.txt` while the API image builds.

Clone the project and open its directory:

```bash
git clone https://github.com/ssaini-ml/budgeting-app.git
cd budgeting-app
```

Start Docker Desktop from your applications. On macOS, you can also run
`open -a Docker`. The shell examples use Bash (macOS/Linux or Git Bash on Windows).

Wait for Docker Desktop to finish starting. Verify the CLI, Compose, and engine:

```bash
docker --version
docker compose version
docker info --format '{{.ServerVersion}}'
```

The last command must print a server version. If it cannot connect to the
Docker daemon, finish starting Docker Desktop before continuing.

### 2. Configure `.env`

For a fresh clone, copy the included configuration template:

```bash
cp .env.example .env
```

If you already have `.env`, keep it and update its settings instead of overwriting
it. The template contains these local defaults and no credentials:

```dotenv
API_PORT=8001
OLLAMA_MODEL=llama3.2:3b
OLLAMA_BASE_URL=http://localhost:11434/v1
OLLAMA_DOCKER_BASE_URL=http://ollama:11434/v1
```

- `API_PORT` selects the host port published by Docker (8001 in these examples).
  Change it and use the matching port in the URLs and curl commands. The API
  continues to listen on port 8000 inside its container.
- `OLLAMA_MODEL` selects the model that Compose downloads and the API uses.
- `OLLAMA_BASE_URL` is for Python running directly on your host.
- `OLLAMA_DOCKER_BASE_URL` is passed to the API container as `OLLAMA_BASE_URL`.
  The hostname `ollama` resolves to the Ollama service inside Docker.

Both URLs include `/v1`. Existing exported environment variables take precedence
over `.env`; unset conflicting values if changes seem to have no effect.
The `.env` file is excluded from Git and the Docker build context. Only the safe
`.env.example` template is shared in the repository.

### 3. Validate and start

Validate without printing credentials from `.env`:

```bash
docker compose config --quiet
```

No output and exit code zero means the Compose configuration is valid.
Start all services in the background:

```bash
docker compose up --build -d
```

This command performs the following startup sequence:

1. Downloads the Ollama image and builds the API image.
2. Starts `ollama` and waits for its health check to pass.
3. Runs `ollama-pull` to download `OLLAMA_MODEL` into Ollama's persistent storage.
4. Starts `api` after the download succeeds, exposing the configured host port (`8001` here).

The first startup can take several minutes or longer on a slow connection.
The startup command waits for the model download before starting the API.
To monitor progress from another terminal:

```bash
docker compose ps -a
docker compose logs --tail=50 -f ollama ollama-pull api
```

Press `Ctrl+C` to stop following logs; the background services keep running.
Expected state after startup:

| Service | Expected state |
| --- | --- |
| `ollama` | Running and healthy |
| `ollama-pull` | Exited with code 0; this is normal |
| `api` | Running, with host port 8001 published |

The API can take a few seconds to finish initializing after its container starts.
Confirm the model is available in Docker:

```bash
docker compose exec ollama ollama list
```

### 4. Verify the API

Open http://localhost:8001/docs. Expand `POST /budget`, choose **Try it out**,
and submit:

```json
{"income": "3000.00", "expenses": "1200.00", "question": "How much is left?"}
```

You can also test from the terminal:

```bash
curl --fail-with-body --max-time 300 -w '\nHTTP %{http_code}\n' \
  http://127.0.0.1:8001/budget \
  -H 'Content-Type: application/json' \
  -d '{"income":"3000.00","expenses":"1200.00","question":"How much is left?"}'
```

Expect HTTP `200` with a JSON `reply` explaining a balance of `1800.00`.
The model's exact wording can vary. The first inference may take longer while
the model loads; this Docker configuration uses CPU inference.

Check a shortfall:

```bash
curl --fail-with-body --max-time 300 -w '\nHTTP %{http_code}\n' \
  http://127.0.0.1:8001/budget \
  -H 'Content-Type: application/json' \
  -d '{"income":"1000.00","expenses":"1200.00","question":"Explain my remaining budget."}'
```

Expect HTTP `200` and a balance of `-200.00`, meaning a shortfall of `200.00`.
Use the same currency and time period for income and expenses.

Check input validation:

```bash
curl --max-time 30 -w '\nHTTP %{http_code}\n' \
  http://127.0.0.1:8001/budget \
  -H 'Content-Type: application/json' \
  -d '{"income":"-1.00","expenses":"0.00"}'
```

Expect HTTP `422`: income and expenses must be nonnegative.
The root URL `/` has no endpoint; use `/docs` or `POST /budget`.

### 5. Change settings, stop, and start again

Python source changes reload automatically. After editing `.env` (including
changing `OLLAMA_MODEL`), recreate the services so the new settings and model
are used:

```bash
docker compose up --build --force-recreate -d
```

Stop the application and Ollama:

```bash
docker compose down
```

Start them again:

```bash
docker compose up --build -d
```

Models remain in the `ollama_data` Docker volume between runs. Do not use
`docker compose down -v` unless you intend to delete those models. Models from
a host Ollama installation are separate; Docker downloads its own copy.
Ollama's port is internal to Compose and is not published to your computer.

## Run without Docker

For this alternative, install Python 3.13 and [Ollama](https://ollama.com/download)
on your host. On macOS, native Ollama can use Apple GPU acceleration, whereas
this Docker configuration uses CPU inference.

Start the Ollama desktop app, or run this in a separate terminal:

```bash
ollama serve
```

If Ollama is already running, use that instance. Download the model selected
in `.env` (the example uses `llama3.2:3b`):

```bash
ollama pull llama3.2:3b
ollama list
```

Stop the Docker stack first if it is using port 8001. From the project directory:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8001 --reload
```

The native Uvicorn command above sets port 8001 explicitly; change its `--port`
argument if needed. `API_PORT` controls only the Docker host port.
The app reads `OLLAMA_MODEL` and `OLLAMA_BASE_URL` from `.env`.
`OLLAMA_DOCKER_BASE_URL` is used only by Compose. No Ollama Python SDK is needed;
the existing OpenAI-compatible client connects to the local Ollama server.
Use the same API checks above. Stop Uvicorn with `Ctrl+C`; restart it after
changing `.env`.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Cannot connect to Docker daemon | Start Docker Desktop and rerun `docker info`. |
| Missing Compose variable | Add the required Ollama settings to `.env` in the project directory. |
| Downloads take a long time | Allow the initial image and model downloads to finish; inspect `ollama-pull` logs once its container starts. |
| `ollama-pull` exited with a nonzero code | Check its logs, network access, and model name, then rerun the startup command. |
| Port already allocated | Choose a free `API_PORT` in `.env`, recreate the services, and update the port in your requests. |
| HTTP 503 from `/budget` | Check Ollama health, model availability, URL settings, and the service logs. |
| HTTP 422 | Check amounts are nonnegative, have at most two decimal places, and the question is not empty. |
| Inference is slow | CPU inference can be slow; check Docker's available memory or use native Ollama for Mac GPU acceleration. |
| `/` returns 404 | Open `/docs`; the application has no root endpoint. |

Useful diagnostic commands:

```bash
docker compose ps -a
docker compose logs --tail=100 ollama ollama-pull api
docker compose exec ollama ollama list
```

Request flow: HTTP request → Pydantic validation → Python budget calculation →
local model explanation → reply.
