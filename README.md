# Observability stand for an HTTP service

A self-contained observability environment around a FastAPI HTTP service:
metrics collection, dashboards, alerting, and synthetic load generation

## Stack

- **app** - FastAPI service exposing Prometheus metrics
- **loadgen** - synthetic traffic generator (profile `load`)
- **prometheus** - scraping and alert rules
- **alertmanager** - routing and deduplication
- **notifier** - webhook receiver that logs incoming alerts
- **grafana** - dashboards, auto-provisioned from `grafana/provisioning/`

## Quick start

### 1. Clone

```bash
git clone https://github.com/pyakushev/app-monitor.git
cd app-monitor
```

### 2. Configure environment

```bash
cp .env.example .env
```

Open `.env` and set at least:

- `GRAFANA_ADMIN_USER` - username for the Grafana admin user
- `GRAFANA_ADMIN_PASSWORD` - password for the Grafana admin user

### 3. Bring it up

```bash
docker compose up -d
```

### 4. Generate traffic (optional)

`loadgen` lives behind the `load` profile, so it is not started by default:

```bash
docker compose --profile load up -d
```

Stop it separately when you no longer need synthetic load:

```bash
docker compose --profile load down
```

### 5. Open

| Service      | URL                       |
|--------------|---------------------------|
| Grafana      | http://localhost:3000     |
| Prometheus   | http://localhost:9090     |
| Alertmanager | http://localhost:9093     |
| App          | http://localhost:8000     |

### 6. Tear down

```bash
docker compose down -v
```

## CI

Both GitHub CI and Jenkins pipelines run the same three stages via `scripts/check.sh`:

| Stage    | What it does              |
|----------|---------------------------|
| `config` | lint / config validation  |
| `test`   | unit + integration tests  |
| `build`  | container image build     |

- **Jenkins** - `Jenkinsfile` (branch `main`)
- **GitHub Actions** - `.github/workflows/`
