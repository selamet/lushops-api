# Sentinel Agent

On-VM collector and executor for **Sentinel**. It is the real-fleet replacement
for the API's built-in `simulator` module: instead of walking fake numbers, it
reads live state from the Docker daemon and drives the same loop.

Each cycle, per container of its app, the agent:

1. **Executes** pending lifecycle actions (`restart` / `stop` / `start`) on the
   matching Docker container and reports the outcome back to the API.
2. **Pushes** real state — status, health, restarts, uptime, CPU/memory/network —
   via `PATCH /containers/{id}`, and stores a metric sample for live containers.

Containers are matched **by name**: the Docker container name must equal the
container `name` registered in the API for the agent's app.

## Stack

- **Python 3.13**
- **httpx** — talks to the Sentinel API (JWT auth, refreshes on 401)
- **docker** SDK — reads `stats`/`inspect` and runs lifecycle actions

## Setup

```bash
cd agent
python -m venv .venv && source .venv/bin/activate
pip install -e .
cp .env.example .env   # then edit
```

On the API, create the service account the agent logs in as and find the app id:

```bash
# operator role: may write metrics, state and action results
curl -X POST $API/auth/register -H 'Content-Type: application/json' \
  -d '{"email":"agent@sentinel.local","fullName":"VM Agent","password":"<strong>","role":"operator"}'
curl $API/apps   # copy the id of the app this VM hosts
```

Set `SENTINEL_AGENT_EMAIL`, `SENTINEL_AGENT_PASSWORD` and `SENTINEL_APP_ID` in `.env`.

## Run

```bash
python -m sentinel_agent
```

> Turn the API simulator **off** (`SIMULATOR_ENABLED=false`) when an agent is
> feeding the same app, otherwise the two fight over the same containers.

## Notes

- The Docker SDK connects via the local socket (`docker.from_env()`); the agent
  must run where it can reach the daemon (root or the `docker` group).
- `net` is reported as cumulative RX+TX in MB; turning it into a per-cycle rate
  is a future improvement.
