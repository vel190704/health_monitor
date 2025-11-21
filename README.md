# Automated Infrastructure Health Monitor (SRE Tool)

A production-style Site Reliability Engineering tool that monitors containerized services, tracks Service Level Indicators (SLIs), enforces Service Level Objectives (SLOs), and provides self-healing capabilities through automated container restarts.

## Overview

This tool provides comprehensive infrastructure health monitoring with:

- **SLI Tracking**: HTTP latency (p50, p95, p99), error rates (4xx/5xx), and uptime/availability metrics
- **SLO Enforcement**: Configurable availability targets (default 99.9%) with rolling window evaluation
- **Self-Healing**: Automated container restart via Bash scripts when health checks fail repeatedly
- **Alerting**: Webhook-based notifications for SLO violations and container restarts
- **CI/CD**: GitHub Actions workflow for linting, testing, and Docker image building

## Tech Stack

- **Python 3.11+**: Core monitoring logic and metrics computation
- **Bash**: Self-healing scripts for container management
- **Docker**: Containerization and orchestration
- **GitHub Actions**: CI/CD pipeline
- **Flask**: Mock webhook server and sample target service (for testing)

## Project Structure

```
.
├── monitor/                 # Core Python modules
│   ├── __init__.py
│   ├── config.py           # Configuration management
│   ├── metrics.py          # SLI computation (latency, error rate, availability)
│   ├── monitor.py          # Main monitoring loop
│   ├── slo.py              # SLO definition and evaluation
│   ├── alerts.py           # Webhook alerting
│   └── logging_utils.py    # Structured logging
├── scripts/
│   ├── health_check.sh     # Bash self-healing script
│   ├── mock_webhook.py     # Mock webhook server for testing
│   └── sample_target_service.py  # Sample service for testing
├── tests/                   # Unit tests
│   ├── test_metrics.py
│   ├── test_slo.py
│   ├── test_monitor.py
│   ├── test_alerts.py
│   └── test_config.py
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
├── pyproject.toml
└── .github/workflows/ci.yml
```

## Quick Start

### Prerequisites

- Python 3.11+
- Docker and Docker Compose
- Bash shell

### Running Locally with Python

1. **Clone and set up the environment:**

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

2. **Configure environment variables:**

```bash
# Copy example environment file
cp .env.example .env

# Edit .env with your settings
# TARGET_URL=http://localhost:8000/health
# WEBHOOK_URL=http://localhost:8080/webhook
# etc.
```

3. **Start sample services (optional, for testing):**

```bash
# Terminal 1: Start mock webhook server
python scripts/mock_webhook.py

# Terminal 2: Start sample target service
python scripts/sample_target_service.py

# Terminal 3: Run the monitor
python -m monitor.monitor
```

### Running with Docker Compose

The easiest way to run the complete stack:

```bash
# Build and start all services
docker-compose up --build

# View logs
docker-compose logs -f monitor

# Stop all services
docker-compose down
```

This will start:
- `target-service`: Sample HTTP service with health endpoint
- `webhook-server`: Mock webhook receiver for alerts
- `monitor`: Health monitoring agent

### Building Docker Image Manually

```bash
# Build the monitor image
docker build -t health-monitor:latest .

# Run the monitor
docker run --rm \
  -e TARGET_URL=http://host.docker.internal:8000/health \
  -e WEBHOOK_URL=http://host.docker.internal:8080/webhook \
  -e CONTAINER_NAME=target-service \
  -v /var/run/docker.sock:/var/run/docker.sock \
  health-monitor:latest
```

## Configuration

Configuration is managed through environment variables (see `.env.example`):

| Variable | Default | Description |
|----------|---------|-------------|
| `TARGET_URL` | `http://localhost:8000/health` | URL to monitor for health checks |
| `POLL_INTERVAL` | `30` | Polling interval in seconds |
| `WEBHOOK_URL` | (optional) | Webhook URL for alerts |
| `SLO_AVAILABILITY_TARGET` | `0.999` | Target availability (0.999 = 99.9%) |
| `SLO_WINDOW_MINUTES` | `60` | Rolling window for SLO evaluation |
| `CONTAINER_NAME` | (optional) | Docker container to monitor/restart |
| `HEALTH_CHECK_TIMEOUT` | `10` | Health check timeout in seconds |
| `MAX_FAILURES_BEFORE_RESTART` | `3` | Consecutive failures before restart |
| `LOG_FILE` | `logs/monitor.log` | Main monitor log file |
| `HEALTH_MONITOR_LOG` | `logs/health_monitor.log` | Bash script log file |

### Example `.env` file:

```bash
TARGET_URL=http://localhost:8000/health
POLL_INTERVAL=30
WEBHOOK_URL=http://localhost:8080/webhook
SLO_AVAILABILITY_TARGET=0.999
SLO_WINDOW_MINUTES=60
CONTAINER_NAME=my-app
MAX_FAILURES_BEFORE_RESTART=3
```

## How It Works

### Monitoring Agent

The Python monitoring agent (`monitor/monitor.py`):

1. **Polls** the target URL at configured intervals
2. **Records** response time, status code, and timestamp for each check
3. **Computes** SLIs: latency stats (p50/p95/p99), error rates, availability
4. **Evaluates** SLOs against rolling time windows
5. **Triggers** alerts when SLOs are violated
6. **Calls** Bash self-healing script when container restart is needed

### Self-Healing Script

The Bash script (`scripts/health_check.sh`):

1. **Checks** container health via Docker inspect or HTTP endpoint
2. **Detects** repeated failures, 5xx errors, or timeouts
3. **Restarts** container using `docker restart` on failure threshold
4. **Logs** all actions to timestamped log file
5. **Uses** safe Bash patterns (`set -euo pipefail`)

**Usage:**
```bash
./scripts/health_check.sh <container_name> <max_retries> <timeout> <healthcheck_url>
```

### SLO Evaluation

The SLO evaluator (`monitor/slo.py`):

- **Defines** 99.9% availability SLO (configurable)
- **Tracks** rolling time window (default: last 60 minutes)
- **Computes** current availability from health check history
- **Marks** SLO as violated when availability < target
- **Triggers** webhook alerts on violation (with cooldown to prevent spam)

### Alerting

Webhook alerts are sent as JSON payloads:

```json
{
  "event": "SLO_VIOLATION",
  "timestamp": "2024-01-15T10:30:00",
  "details": {
    "slo": "availability_99.9",
    "target": 0.999,
    "current_value": 0.95,
    "window_minutes": 60,
    "violation_severity": "high"
  }
}
```

Event types:
- `SLO_VIOLATION`: When SLO target is not met
- `CONTAINER_RESTART`: When container is restarted by self-healing

## Testing

### Run Tests Locally

```bash
# Install test dependencies
pip install -r requirements.txt

# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ -v --cov=monitor --cov-report=term-missing

# Run specific test file
pytest tests/test_metrics.py -v
```

### Run Linter

```bash
# Check code style
ruff check monitor/ tests/

# Format code
ruff format monitor/ tests/
```

### CI Locally

The GitHub Actions workflow can be simulated:

```bash
# Run linter
ruff check monitor/ tests/

# Run tests
pytest tests/ -v --cov=monitor

# Build Docker image
docker build -t health-monitor:ci .
```

## CI/CD

GitHub Actions workflow (`.github/workflows/ci.yml`) runs on push/PR to `main`:

1. **Checkout** code
2. **Set up** Python 3.11
3. **Install** dependencies
4. **Run** linter (ruff)
5. **Run** tests (pytest with coverage)
6. **Build** Docker image

## Key Features

### SLI Metrics

- **Latency**: p50, p95, p99, average, min, max
- **Error Rate**: Total errors, 4xx/5xx counts, connection errors
- **Availability**: Success rate, uptime percentage

### SLO Management

- Configurable availability targets
- Rolling window evaluation
- Violation detection and alerting
- Error rate thresholds

### Self-Healing

- Automatic container restart on repeated failures
- Configurable failure thresholds
- Docker healthcheck integration
- HTTP endpoint fallback
- Comprehensive logging

### Observability

- Structured logging with timestamps
- Log files for monitor and bash script
- Alert webhooks with JSON payloads
- Health check history tracking

## Example Output

Monitor logs show:
```
2024-01-15 10:30:00 - monitor.monitor - INFO - Health check OK: 200 in 125.50ms
2024-01-15 10:30:00 - monitor.monitor - INFO - SLO availability_99.9: 0.9995 (target: 0.9990, met: True)
2024-01-15 10:35:00 - monitor.monitor - WARNING - Health check failed: status=500, consecutive_failures=3
2024-01-15 10:35:00 - monitor.monitor - WARNING - Container restart triggered for target-service
2024-01-15 10:35:05 - monitor.monitor - INFO - Container target-service restarted successfully
```

## Development

### Adding New SLIs

Extend `monitor/metrics.py` with new computation functions and add corresponding tests.

### Customizing SLOs

Modify `monitor/slo.py` to add new SLO types or evaluation logic.

### Extending Self-Healing

Enhance `scripts/health_check.sh` with additional health check methods or recovery strategies.

## License

This is a demonstration project for SRE tooling practices.

## Contributing

1. Follow Python style guidelines (ruff)
2. Add tests for new functionality
3. Update README for user-facing changes
4. Ensure CI passes before submitting PRs

