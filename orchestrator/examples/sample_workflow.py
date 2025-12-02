#!/usr/bin/env python3
"""
Example: Creating and running a workflow via the API.

This script demonstrates how to programmatically create and manage workflows.
"""

import requests
import time

BASE_URL = "http://localhost:8000/api"


def create_sample_workflow():
    """Create a sample data pipeline workflow."""

    workflow_data = {
        "name": "sample-data-pipeline",
        "description": "A sample ETL data pipeline demonstrating the orchestrator",
        "is_active": True,
        "max_retries": 3,
        "retry_delay": 30,
        "timeout": 7200,
        "tasks": [
            {
                "name": "check-source",
                "description": "Check if data source is available",
                "task_type": "shell_command",
                "command": "echo 'Checking data source...' && sleep 2 && echo 'Source OK'",
                "timeout": 60,
                "max_retries": 3,
                "position_x": 50,
                "position_y": 50
            },
            {
                "name": "extract-data",
                "description": "Extract data from source",
                "task_type": "shell_command",
                "command": "echo 'Extracting data...' && sleep 3 && echo 'Extracted 1000 records'",
                "timeout": 300,
                "max_retries": 2,
                "dependency_ids": [0],
                "position_x": 250,
                "position_y": 50
            },
            {
                "name": "validate-data",
                "description": "Validate extracted data",
                "task_type": "shell_command",
                "command": "echo 'Validating...' && sleep 2 && echo 'Validation passed'",
                "timeout": 120,
                "dependency_ids": [1],
                "position_x": 450,
                "position_y": 0
            },
            {
                "name": "transform-data",
                "description": "Transform data for loading",
                "task_type": "shell_command",
                "command": "echo 'Transforming data...' && sleep 4 && echo 'Transformed successfully'",
                "timeout": 600,
                "dependency_ids": [1],
                "position_x": 450,
                "position_y": 100
            },
            {
                "name": "load-data",
                "description": "Load data into destination",
                "task_type": "shell_command",
                "command": "echo 'Loading data...' && sleep 3 && echo 'Loaded 1000 records'",
                "timeout": 300,
                "dependency_ids": [2, 3],
                "position_x": 650,
                "position_y": 50
            },
            {
                "name": "send-notification",
                "description": "Send completion notification",
                "task_type": "shell_command",
                "command": "echo 'Pipeline completed successfully!'",
                "timeout": 30,
                "dependency_ids": [4],
                "position_x": 850,
                "position_y": 50
            }
        ]
    }

    response = requests.post(f"{BASE_URL}/workflows", json=workflow_data)
    response.raise_for_status()
    return response.json()


def run_workflow(workflow_id: int):
    """Trigger a workflow run."""
    response = requests.post(f"{BASE_URL}/workflows/{workflow_id}/run", json={})
    response.raise_for_status()
    return response.json()


def get_run_status(run_id: int):
    """Get the current status of a run."""
    response = requests.get(f"{BASE_URL}/runs/{run_id}")
    response.raise_for_status()
    return response.json()


def create_schedule(workflow_id: int):
    """Create a schedule for the workflow."""
    schedule_data = {
        "workflow_id": workflow_id,
        "name": "hourly-run",
        "schedule_type": "interval",
        "interval_seconds": 3600,
        "is_active": True,
        "timezone": "UTC"
    }

    response = requests.post(f"{BASE_URL}/schedules", json=schedule_data)
    response.raise_for_status()
    return response.json()


def main():
    print("Creating sample workflow...")
    workflow = create_sample_workflow()
    print(f"Created workflow: {workflow['name']} (ID: {workflow['id']})")
    print(f"Tasks: {len(workflow['tasks'])}")

    print("\nTriggering workflow run...")
    run = run_workflow(workflow['id'])
    print(f"Started run #{run['id']}")

    print("\nMonitoring run status...")
    while True:
        status = get_run_status(run['id'])
        task_statuses = {tr['task_name']: tr['status'] for tr in status['task_runs']}

        print(f"  Run status: {status['status']}")
        for name, task_status in task_statuses.items():
            print(f"    - {name}: {task_status}")

        if status['status'] in ['success', 'failed', 'cancelled']:
            break

        time.sleep(2)

    print(f"\nRun completed with status: {status['status']}")
    if status['duration']:
        print(f"Total duration: {status['duration']:.1f} seconds")

    print("\nCreating hourly schedule...")
    schedule = create_schedule(workflow['id'])
    print(f"Created schedule: {schedule['name']}")
    print(f"Next run at: {schedule['next_run_at']}")


if __name__ == "__main__":
    main()
