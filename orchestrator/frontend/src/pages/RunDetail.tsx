import { useEffect, useState, useCallback } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { ArrowLeftIcon, StopIcon, ArrowPathIcon } from '@heroicons/react/24/outline';
import Card, { CardHeader } from '../components/Card';
import Button from '../components/Button';
import StatusBadge from '../components/StatusBadge';
import LogViewer from '../components/LogViewer';
import DAGViewer from '../components/DAGViewer';
import { getRun, getWorkflow, getTaskLogs, cancelRun } from '../services/api';
import type { WorkflowRun, Workflow, ProcessLog, TaskRun, WSMessage } from '../types';
import { formatDate, formatDuration } from '../utils/formatters';
import useWebSocket from '../hooks/useWebSocket';
import useInterval from '../hooks/useInterval';

export default function RunDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [run, setRun] = useState<WorkflowRun | null>(null);
  const [workflow, setWorkflow] = useState<Workflow | null>(null);
  const [selectedTaskRun, setSelectedTaskRun] = useState<TaskRun | null>(null);
  const [logs, setLogs] = useState<ProcessLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [logsLoading, setLogsLoading] = useState(false);
  const [cancelling, setCancelling] = useState(false);

  const fetchRun = async () => {
    try {
      const runData = await getRun(Number(id));
      setRun(runData);

      if (!workflow) {
        const workflowData = await getWorkflow(runData.workflow_id);
        setWorkflow(workflowData);
      }

      // Auto-select first running or failed task
      if (!selectedTaskRun && runData.task_runs.length > 0) {
        const running = runData.task_runs.find((tr) => tr.status === 'running');
        const failed = runData.task_runs.find((tr) => tr.status === 'failed');
        setSelectedTaskRun(running || failed || runData.task_runs[0]);
      }
    } catch (error) {
      console.error('Failed to fetch run:', error);
    } finally {
      setLoading(false);
    }
  };

  const fetchLogs = async () => {
    if (!run || !selectedTaskRun) return;

    setLogsLoading(true);
    try {
      const logsData = await getTaskLogs(run.id, selectedTaskRun.id, { limit: 500 });
      setLogs(logsData);
    } catch (error) {
      console.error('Failed to fetch logs:', error);
    } finally {
      setLogsLoading(false);
    }
  };

  useEffect(() => {
    fetchRun();
  }, [id]);

  useEffect(() => {
    if (selectedTaskRun) {
      fetchLogs();
    }
  }, [selectedTaskRun?.id]);

  // Refresh while running
  const isRunning = run?.status === 'running' || run?.status === 'pending';
  useInterval(fetchRun, isRunning ? 2000 : null);
  useInterval(fetchLogs, isRunning && selectedTaskRun ? 2000 : null);

  // WebSocket for real-time updates
  const handleWSMessage = useCallback((message: WSMessage) => {
    if (message.workflow_run_id !== Number(id)) return;

    if (message.type === 'process_output' && message.task_run_id === selectedTaskRun?.id) {
      const data = message.data as { stream: string; message: string };
      setLogs((prev) => [
        ...prev,
        {
          id: Date.now(),
          timestamp: message.timestamp,
          level: data.stream === 'stderr' ? 'ERROR' : 'INFO',
          stream: data.stream as 'stdout' | 'stderr',
          message: data.message,
        },
      ]);
    }

    // Refresh on status changes
    if (
      message.type === 'task_started' ||
      message.type === 'task_completed' ||
      message.type === 'task_failed' ||
      message.type === 'workflow_completed' ||
      message.type === 'workflow_failed'
    ) {
      fetchRun();
    }
  }, [id, selectedTaskRun?.id]);

  const { subscribe, unsubscribe } = useWebSocket(handleWSMessage);

  useEffect(() => {
    if (run) {
      subscribe(run.id);
      return () => unsubscribe(run.id);
    }
  }, [run?.id, subscribe, unsubscribe]);

  const handleCancel = async () => {
    if (!run || !confirm('Cancel this run?')) return;

    setCancelling(true);
    try {
      await cancelRun(run.id);
      fetchRun();
    } catch (error) {
      console.error('Failed to cancel run:', error);
    } finally {
      setCancelling(false);
    }
  };

  const handleTaskClick = (taskId: number) => {
    const taskRun = run?.task_runs.find((tr) => tr.task_id === taskId);
    if (taskRun) {
      setSelectedTaskRun(taskRun);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600"></div>
      </div>
    );
  }

  if (!run) {
    return (
      <div className="text-center py-12">
        <p className="text-gray-500">Run not found</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-4">
          <Button variant="ghost" onClick={() => navigate('/runs')}>
            <ArrowLeftIcon className="h-5 w-5" />
          </Button>
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-2xl font-bold text-gray-900">
                Run #{run.id}
              </h1>
              <StatusBadge status={run.status} />
            </div>
            <Link
              to={`/workflows/${run.workflow_id}`}
              className="text-primary-600 hover:text-primary-700"
            >
              {run.workflow_name}
            </Link>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {isRunning && (
            <Button variant="danger" onClick={handleCancel} loading={cancelling}>
              <StopIcon className="h-5 w-5 mr-2" />
              Cancel
            </Button>
          )}
          <Button variant="secondary" onClick={fetchRun}>
            <ArrowPathIcon className="h-5 w-5 mr-2" />
            Refresh
          </Button>
        </div>
      </div>

      {/* Run Info */}
      <Card>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div>
            <p className="text-sm text-gray-500">Triggered By</p>
            <p className="font-medium capitalize">{run.triggered_by}</p>
          </div>
          <div>
            <p className="text-sm text-gray-500">Started</p>
            <p className="font-medium">
              {run.started_at ? formatDate(run.started_at) : 'Pending'}
            </p>
          </div>
          <div>
            <p className="text-sm text-gray-500">Duration</p>
            <p className="font-medium">
              {run.duration ? formatDuration(run.duration) : '-'}
            </p>
          </div>
          <div>
            <p className="text-sm text-gray-500">Tasks</p>
            <p className="font-medium">
              {run.task_runs.filter((tr) => tr.status === 'success').length}/
              {run.task_runs.length} completed
            </p>
          </div>
        </div>
        {run.error_message && (
          <div className="mt-4 p-3 bg-red-50 border border-red-200 rounded-lg">
            <p className="text-sm text-red-700">{run.error_message}</p>
          </div>
        )}
      </Card>

      {/* DAG Visualization */}
      {workflow && (
        <Card>
          <CardHeader title="Execution Graph" />
          <DAGViewer
            tasks={workflow.tasks}
            taskRuns={run.task_runs}
            onTaskClick={(task) => handleTaskClick(task.id)}
          />
        </Card>
      )}

      {/* Task Runs */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Task List */}
        <Card>
          <CardHeader title="Tasks" />
          <div className="space-y-2">
            {run.task_runs.map((taskRun) => (
              <button
                key={taskRun.id}
                onClick={() => setSelectedTaskRun(taskRun)}
                className={`w-full text-left p-3 rounded-lg border transition-colors ${
                  selectedTaskRun?.id === taskRun.id
                    ? 'border-primary-500 bg-primary-50'
                    : 'border-gray-200 hover:bg-gray-50'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-medium text-gray-900 truncate">
                    {taskRun.task_name}
                  </span>
                  <StatusBadge status={taskRun.status} size="sm" />
                </div>
                <div className="flex items-center gap-4 mt-1 text-sm text-gray-500">
                  {taskRun.duration && (
                    <span>{formatDuration(taskRun.duration)}</span>
                  )}
                  {taskRun.attempt > 1 && (
                    <span>Attempt {taskRun.attempt}</span>
                  )}
                </div>
              </button>
            ))}
          </div>
        </Card>

        {/* Task Details & Logs */}
        <div className="lg:col-span-2 space-y-6">
          {selectedTaskRun && (
            <>
              <Card>
                <CardHeader title={`Task: ${selectedTaskRun.task_name}`} />
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  <div>
                    <p className="text-sm text-gray-500">Status</p>
                    <StatusBadge status={selectedTaskRun.status} size="sm" />
                  </div>
                  <div>
                    <p className="text-sm text-gray-500">Duration</p>
                    <p className="font-medium">
                      {selectedTaskRun.duration
                        ? formatDuration(selectedTaskRun.duration)
                        : '-'}
                    </p>
                  </div>
                  <div>
                    <p className="text-sm text-gray-500">Exit Code</p>
                    <p className="font-medium">
                      {selectedTaskRun.exit_code ?? '-'}
                    </p>
                  </div>
                  <div>
                    <p className="text-sm text-gray-500">PID</p>
                    <p className="font-medium">{selectedTaskRun.pid ?? '-'}</p>
                  </div>
                </div>
                {selectedTaskRun.error_message && (
                  <div className="mt-4 p-3 bg-red-50 border border-red-200 rounded-lg">
                    <p className="text-sm text-red-700 font-mono whitespace-pre-wrap">
                      {selectedTaskRun.error_message}
                    </p>
                  </div>
                )}
              </Card>

              <Card>
                <CardHeader
                  title="Logs"
                  subtitle={`${logs.length} lines`}
                />
                <LogViewer
                  logs={logs}
                  loading={logsLoading}
                  autoScroll={isRunning}
                  maxHeight="500px"
                />
              </Card>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
