import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { FunnelIcon, XMarkIcon } from '@heroicons/react/24/outline';
import Card from '../components/Card';
import Button from '../components/Button';
import StatusBadge from '../components/StatusBadge';
import { getRuns, getWorkflows } from '../services/api';
import type { WorkflowRunListItem, WorkflowListItem, RunStatus } from '../types';
import { formatRelativeTime, formatDuration } from '../utils/formatters';
import useInterval from '../hooks/useInterval';

const STATUS_OPTIONS: RunStatus[] = ['pending', 'running', 'success', 'failed', 'cancelled'];

export default function Runs() {
  const [runs, setRuns] = useState<WorkflowRunListItem[]>([]);
  const [workflows, setWorkflows] = useState<WorkflowListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({
    workflow_id: undefined as number | undefined,
    status: undefined as RunStatus | undefined,
  });
  const [showFilters, setShowFilters] = useState(false);

  const fetchData = async () => {
    try {
      const [runsData, workflowsData] = await Promise.all([
        getRuns({
          workflow_id: filters.workflow_id,
          status: filters.status,
          limit: 50,
        }),
        getWorkflows(),
      ]);
      setRuns(runsData);
      setWorkflows(workflowsData);
    } catch (error) {
      console.error('Failed to fetch runs:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [filters]);

  useInterval(fetchData, 5000);

  const clearFilters = () => {
    setFilters({ workflow_id: undefined, status: undefined });
  };

  const hasFilters = filters.workflow_id !== undefined || filters.status !== undefined;

  if (loading && runs.length === 0) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Runs</h1>
          <p className="text-gray-500 mt-1">Monitor workflow executions</p>
        </div>
        <Button
          variant="secondary"
          onClick={() => setShowFilters(!showFilters)}
          className={hasFilters ? 'ring-2 ring-primary-500' : ''}
        >
          <FunnelIcon className="h-5 w-5 mr-2" />
          Filters
          {hasFilters && (
            <span className="ml-2 px-2 py-0.5 bg-primary-100 text-primary-700 rounded-full text-xs">
              Active
            </span>
          )}
        </Button>
      </div>

      {/* Filters */}
      {showFilters && (
        <Card>
          <div className="flex flex-wrap items-end gap-4">
            <div className="flex-1 min-w-[200px]">
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Workflow
              </label>
              <select
                value={filters.workflow_id || ''}
                onChange={(e) =>
                  setFilters({
                    ...filters,
                    workflow_id: e.target.value ? Number(e.target.value) : undefined,
                  })
                }
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500"
              >
                <option value="">All Workflows</option>
                {workflows.map((wf) => (
                  <option key={wf.id} value={wf.id}>
                    {wf.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex-1 min-w-[200px]">
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Status
              </label>
              <select
                value={filters.status || ''}
                onChange={(e) =>
                  setFilters({
                    ...filters,
                    status: e.target.value ? (e.target.value as RunStatus) : undefined,
                  })
                }
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500"
              >
                <option value="">All Statuses</option>
                {STATUS_OPTIONS.map((status) => (
                  <option key={status} value={status}>
                    {status.charAt(0).toUpperCase() + status.slice(1)}
                  </option>
                ))}
              </select>
            </div>

            {hasFilters && (
              <Button variant="ghost" onClick={clearFilters}>
                <XMarkIcon className="h-5 w-5 mr-1" />
                Clear
              </Button>
            )}
          </div>
        </Card>
      )}

      {/* Runs List */}
      <Card padding={false}>
        {runs.length === 0 ? (
          <div className="text-center py-12 text-gray-500">
            <p>No runs found</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Workflow
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Status
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Progress
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Triggered
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Duration
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Started
                  </th>
                </tr>
              </thead>
              <tbody className="bg-white divide-y divide-gray-200">
                {runs.map((run) => (
                  <tr key={run.id} className="hover:bg-gray-50">
                    <td className="px-6 py-4 whitespace-nowrap">
                      <Link
                        to={`/runs/${run.id}`}
                        className="text-primary-600 hover:text-primary-700 font-medium"
                      >
                        {run.workflow_name}
                      </Link>
                      <span className="ml-2 text-gray-400 text-sm">#{run.id}</span>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <StatusBadge status={run.status} size="sm" />
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <div className="flex items-center gap-2">
                        <div className="flex-1 max-w-[100px] bg-gray-200 rounded-full h-2">
                          <div
                            className={`h-2 rounded-full transition-all ${
                              run.tasks_failed > 0
                                ? 'bg-red-500'
                                : run.tasks_completed === run.task_count
                                ? 'bg-green-500'
                                : 'bg-blue-500'
                            }`}
                            style={{
                              width: `${
                                run.task_count > 0
                                  ? ((run.tasks_completed + run.tasks_failed) / run.task_count) * 100
                                  : 0
                              }%`,
                            }}
                          />
                        </div>
                        <span className="text-sm text-gray-500">
                          {run.tasks_completed}/{run.task_count}
                        </span>
                      </div>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                      <span className="capitalize">{run.triggered_by}</span>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                      {run.duration ? formatDuration(run.duration) : '-'}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                      {run.started_at ? formatRelativeTime(run.started_at) : 'Pending'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
