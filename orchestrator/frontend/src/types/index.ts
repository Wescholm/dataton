export type TaskType = 'python_script' | 'python_function' | 'shell_command' | 'http_request';
export type RunStatus = 'pending' | 'running' | 'success' | 'failed' | 'cancelled' | 'skipped' | 'retrying';

export interface Task {
  id: number;
  workflow_id: number;
  name: string;
  description?: string;
  task_type: TaskType;
  command?: string;
  script_path?: string;
  function_name?: string;
  working_dir?: string;
  env_vars: Record<string, string>;
  args: string[];
  kwargs: Record<string, unknown>;
  timeout: number;
  max_retries: number;
  retry_delay: number;
  position_x: number;
  position_y: number;
  dependency_ids: number[];
  created_at: string;
  updated_at: string;
}

export interface Workflow {
  id: number;
  name: string;
  description?: string;
  is_active: boolean;
  max_retries: number;
  retry_delay: number;
  timeout: number;
  config: Record<string, unknown>;
  tasks: Task[];
  created_at: string;
  updated_at: string;
}

export interface WorkflowListItem {
  id: number;
  name: string;
  description?: string;
  is_active: boolean;
  task_count: number;
  last_run_status?: RunStatus;
  last_run_at?: string;
  created_at: string;
  updated_at: string;
}

export interface TaskRun {
  id: number;
  task_id: number;
  task_name: string;
  status: RunStatus;
  attempt: number;
  pid?: number;
  started_at?: string;
  finished_at?: string;
  duration?: number;
  exit_code?: number;
  error_message?: string;
  cpu_percent?: number;
  memory_mb?: number;
  created_at: string;
}

export interface WorkflowRun {
  id: number;
  workflow_id: number;
  workflow_name: string;
  status: RunStatus;
  triggered_by: string;
  started_at?: string;
  finished_at?: string;
  duration?: number;
  error_message?: string;
  config: Record<string, unknown>;
  task_runs: TaskRun[];
  created_at: string;
}

export interface WorkflowRunListItem {
  id: number;
  workflow_id: number;
  workflow_name: string;
  status: RunStatus;
  triggered_by: string;
  started_at?: string;
  finished_at?: string;
  duration?: number;
  task_count: number;
  tasks_completed: number;
  tasks_failed: number;
  created_at: string;
}

export interface Schedule {
  id: number;
  workflow_id: number;
  workflow_name: string;
  name: string;
  schedule_type: 'cron' | 'interval';
  cron_expression?: string;
  interval_seconds?: number;
  is_active: boolean;
  timezone: string;
  config: Record<string, unknown>;
  last_run_at?: string;
  next_run_at?: string;
  created_at: string;
  updated_at: string;
}

export interface ProcessLog {
  id: number;
  timestamp: string;
  level: string;
  stream: 'stdout' | 'stderr';
  message: string;
}

export interface SystemStatus {
  orchestrator: {
    workflows: number;
    active_runs: number;
    active_schedules: number;
    running_processes: number;
    max_processes: number;
    websocket_connections: number;
  };
  system: {
    cpu_percent: number;
    memory: {
      total_gb: number;
      used_gb: number;
      percent: number;
    };
    disk: {
      total_gb: number;
      used_gb: number;
      percent: number;
    };
  };
  timestamp: string;
}

export interface WSMessage {
  type: string;
  timestamp: string;
  workflow_run_id?: number;
  task_run_id?: number;
  data?: unknown;
}
