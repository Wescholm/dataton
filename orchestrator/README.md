# Local Process Orchestrator

A lightweight, local process orchestrator for Python workflows - similar to Airflow but designed for local development and small-scale deployments.

## Features

- **DAG-based Workflows**: Define workflows with task dependencies
- **Multiple Task Types**: Python scripts, shell commands, Python functions
- **Real-time Monitoring**: WebSocket-based live updates for running processes
- **Process Management**: Run up to 50 concurrent Python processes
- **Scheduling**: Cron-based and interval-based scheduling
- **Retry Logic**: Configurable retries with exponential backoff
- **Modern UI**: React-based dashboard with DAG visualization
- **Lightweight**: SQLite database, no external dependencies

## Quick Start

### Using Docker (Recommended)

```bash
cd orchestrator
docker-compose up -d
```

Access the UI at http://localhost:3000

### Manual Setup

#### Backend

```bash
cd orchestrator/backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run the server
python -m uvicorn app.main:app --reload --port 8000
```

#### Frontend

```bash
cd orchestrator/frontend

# Install dependencies
npm install

# Run development server
npm run dev
```

Access the UI at http://localhost:3000

## Architecture

```
orchestrator/
├── backend/
│   └── app/
│       ├── api/           # REST API endpoints
│       ├── core/          # Configuration, database
│       ├── models/        # SQLAlchemy models
│       ├── schemas/       # Pydantic schemas
│       └── services/      # Business logic
│           ├── process_manager.py   # Process execution
│           ├── workflow_executor.py # DAG execution
│           ├── scheduler.py         # Cron scheduling
│           └── websocket_manager.py # Real-time updates
└── frontend/
    └── src/
        ├── components/    # Reusable UI components
        ├── pages/         # Page components
        ├── services/      # API client
        └── hooks/         # React hooks
```

## API Reference

### Workflows

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/workflows` | List all workflows |
| POST | `/api/workflows` | Create a workflow |
| GET | `/api/workflows/{id}` | Get workflow details |
| PUT | `/api/workflows/{id}` | Update workflow |
| DELETE | `/api/workflows/{id}` | Delete workflow |
| POST | `/api/workflows/{id}/run` | Trigger workflow execution |

### Tasks

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/workflows/{id}/tasks` | Add task to workflow |
| PUT | `/api/workflows/{id}/tasks/{task_id}` | Update task |
| DELETE | `/api/workflows/{id}/tasks/{task_id}` | Delete task |

### Runs

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/runs` | List workflow runs |
| GET | `/api/runs/{id}` | Get run details |
| POST | `/api/runs/{id}/cancel` | Cancel running workflow |
| GET | `/api/runs/{id}/tasks/{task_id}/logs` | Get task logs |

### Schedules

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/schedules` | List schedules |
| POST | `/api/schedules` | Create schedule |
| PUT | `/api/schedules/{id}` | Update schedule |
| DELETE | `/api/schedules/{id}` | Delete schedule |
| POST | `/api/schedules/{id}/toggle` | Toggle schedule active state |

### System

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/system/health` | Health check |
| GET | `/api/system/status` | System status |
| GET | `/api/system/processes` | List running processes |

## Usage Examples

### Creating a Workflow via API

```python
import requests

# Create a workflow with tasks
workflow = requests.post("http://localhost:8000/api/workflows", json={
    "name": "data-pipeline",
    "description": "Daily data processing pipeline",
    "tasks": [
        {
            "name": "extract",
            "task_type": "python_script",
            "script_path": "/path/to/extract.py",
            "timeout": 3600
        },
        {
            "name": "transform",
            "task_type": "python_script",
            "script_path": "/path/to/transform.py",
            "dependency_ids": [0]  # Depends on extract (index 0)
        },
        {
            "name": "load",
            "task_type": "shell_command",
            "command": "python /path/to/load.py --config prod",
            "dependency_ids": [1]  # Depends on transform (index 1)
        }
    ]
}).json()

# Trigger the workflow
run = requests.post(f"http://localhost:8000/api/workflows/{workflow['id']}/run").json()
print(f"Started run #{run['id']}")
```

### Creating a Schedule

```python
# Schedule workflow to run daily at 9 AM
schedule = requests.post("http://localhost:8000/api/schedules", json={
    "workflow_id": workflow['id'],
    "name": "daily-run",
    "schedule_type": "cron",
    "cron_expression": "0 9 * * *",
    "timezone": "America/New_York"
}).json()
```

### WebSocket Connection

```javascript
const ws = new WebSocket('ws://localhost:8000/api/ws');

ws.onopen = () => {
    // Subscribe to a workflow run
    ws.send(JSON.stringify({
        action: 'subscribe',
        workflow_run_id: 1
    }));
};

ws.onmessage = (event) => {
    const message = JSON.parse(event.data);
    console.log('Event:', message.type, message.data);
};
```

## Task Types

### Python Script
```json
{
    "task_type": "python_script",
    "script_path": "/path/to/script.py",
    "args": ["--arg1", "value1"],
    "working_dir": "/path/to/workdir",
    "env_vars": {"ENV_VAR": "value"}
}
```

### Shell Command
```json
{
    "task_type": "shell_command",
    "command": "python script.py && echo 'done'",
    "working_dir": "/path/to/workdir"
}
```

### Python Function
```json
{
    "task_type": "python_function",
    "script_path": "mymodule.tasks",
    "function_name": "process_data",
    "args": ["arg1"],
    "kwargs": {"key": "value"}
}
```

## Configuration

Environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite+aiosqlite:///./orchestrator.db` | Database connection string |
| `HOST` | `0.0.0.0` | Server host |
| `PORT` | `8000` | Server port |
| `DEBUG` | `true` | Debug mode |
| `MAX_CONCURRENT_PROCESSES` | `50` | Maximum concurrent processes |
| `LOG_BUFFER_SIZE` | `10000` | Lines to buffer per process |

## Development

### Running Tests

```bash
cd backend
pytest
```

### Building for Production

```bash
# Backend
docker build -t orchestrator-backend ./backend

# Frontend
docker build -t orchestrator-frontend ./frontend
```

## License

MIT License
