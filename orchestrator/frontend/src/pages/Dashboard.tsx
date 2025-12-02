import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  CubeTransparentIcon,
  PlayCircleIcon,
  ClockIcon,
  CpuChipIcon,
  CheckCircleIcon,
  XCircleIcon,
} from '@heroicons/react/24/outline';
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
} from 'recharts';
import Card, { CardHeader } from '../components/Card';
import StatusBadge from '../components/StatusBadge';
import { getSystemStatus, getRuns, getRunStats } from '../services/api';
import type { SystemStatus, WorkflowRunListItem } from '../types';
import { formatRelativeTime, formatDuration } from '../utils/formatters';
import useInterval from '../hooks/useInterval';

const COLORS = ['#22c55e', '#ef4444', '#f59e0b', '#6b7280', '#3b82f6'];

export default function Dashboard() {
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [recentRuns, setRecentRuns] = useState<WorkflowRunListItem[]>([]);
  const [stats, setStats] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  const fetchData = async () => {
    try {
      const [statusData, runsData, statsData] = await Promise.all([
        getSystemStatus(),
        getRuns({ limit: 5 }),
        getRunStats(7),
      ]);
      setStatus(statusData);
      setRecentRuns(runsData);
      setStats(statsData);
    } catch (error) {
      console.error('Failed to fetch dashboard data:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  useInterval(fetchData, 10000);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600"></div>
      </div>
    );
  }

  const statusCounts = stats?.status_counts || {};
  const pieData = Object.entries(statusCounts).map(([name, value]) => ({
    name: name.charAt(0).toUpperCase() + name.slice(1),
    value: value as number,
  }));

  const runsByDay = Object.entries(stats?.runs_per_day || {}).map(([date, count]) => ({
    date: new Date(date).toLocaleDateString('en-US', { weekday: 'short' }),
    runs: count,
  }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
        <p className="text-gray-500 mt-1">Overview of your process orchestration</p>
      </div>

      {/* Stats cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card>
          <div className="flex items-center">
            <div className="p-3 rounded-lg bg-primary-100">
              <CubeTransparentIcon className="h-6 w-6 text-primary-600" />
            </div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-500">Workflows</p>
              <p className="text-2xl font-semibold text-gray-900">
                {status?.orchestrator.workflows || 0}
              </p>
            </div>
          </div>
        </Card>

        <Card>
          <div className="flex items-center">
            <div className="p-3 rounded-lg bg-blue-100">
              <PlayCircleIcon className="h-6 w-6 text-blue-600" />
            </div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-500">Active Runs</p>
              <p className="text-2xl font-semibold text-gray-900">
                {status?.orchestrator.active_runs || 0}
              </p>
            </div>
          </div>
        </Card>

        <Card>
          <div className="flex items-center">
            <div className="p-3 rounded-lg bg-green-100">
              <ClockIcon className="h-6 w-6 text-green-600" />
            </div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-500">Active Schedules</p>
              <p className="text-2xl font-semibold text-gray-900">
                {status?.orchestrator.active_schedules || 0}
              </p>
            </div>
          </div>
        </Card>

        <Card>
          <div className="flex items-center">
            <div className="p-3 rounded-lg bg-orange-100">
              <CpuChipIcon className="h-6 w-6 text-orange-600" />
            </div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-500">Running Processes</p>
              <p className="text-2xl font-semibold text-gray-900">
                {status?.orchestrator.running_processes || 0}
                <span className="text-sm text-gray-500 font-normal">
                  /{status?.orchestrator.max_processes}
                </span>
              </p>
            </div>
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Runs chart */}
        <Card>
          <CardHeader title="Runs This Week" />
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={runsByDay}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="date" />
                <YAxis />
                <Tooltip />
                <Area
                  type="monotone"
                  dataKey="runs"
                  stroke="#6366f1"
                  fill="#e0e7ff"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>

        {/* Status breakdown */}
        <Card>
          <CardHeader
            title="Run Status Distribution"
            subtitle={`${stats?.total_runs || 0} total runs`}
          />
          <div className="h-64 flex items-center justify-center">
            {pieData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={pieData}
                    cx="50%"
                    cy="50%"
                    innerRadius={60}
                    outerRadius={80}
                    paddingAngle={5}
                    dataKey="value"
                    label={({ name, percent }) =>
                      `${name} (${(percent * 100).toFixed(0)}%)`
                    }
                  >
                    {pieData.map((_, index) => (
                      <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <p className="text-gray-500">No data available</p>
            )}
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Recent runs */}
        <Card>
          <CardHeader
            title="Recent Runs"
            action={
              <Link to="/runs" className="text-sm text-primary-600 hover:text-primary-700">
                View all
              </Link>
            }
          />
          <div className="space-y-3">
            {recentRuns.length === 0 ? (
              <p className="text-gray-500 text-center py-4">No runs yet</p>
            ) : (
              recentRuns.map((run) => (
                <Link
                  key={run.id}
                  to={`/runs/${run.id}`}
                  className="block p-3 rounded-lg border border-gray-200 hover:bg-gray-50 transition-colors"
                >
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="font-medium text-gray-900">{run.workflow_name}</p>
                      <p className="text-sm text-gray-500">
                        {formatRelativeTime(run.created_at)}
                      </p>
                    </div>
                    <div className="text-right">
                      <StatusBadge status={run.status} size="sm" />
                      {run.duration && (
                        <p className="text-sm text-gray-500 mt-1">
                          {formatDuration(run.duration)}
                        </p>
                      )}
                    </div>
                  </div>
                </Link>
              ))
            )}
          </div>
        </Card>

        {/* System resources */}
        <Card>
          <CardHeader title="System Resources" />
          {status && (
            <div className="space-y-4">
              <div>
                <div className="flex justify-between text-sm mb-1">
                  <span className="text-gray-600">CPU Usage</span>
                  <span className="font-medium">{status.system.cpu_percent}%</span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div
                    className="bg-primary-600 h-2 rounded-full transition-all"
                    style={{ width: `${status.system.cpu_percent}%` }}
                  />
                </div>
              </div>

              <div>
                <div className="flex justify-between text-sm mb-1">
                  <span className="text-gray-600">Memory</span>
                  <span className="font-medium">
                    {status.system.memory.used_gb.toFixed(1)} / {status.system.memory.total_gb.toFixed(1)} GB
                  </span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div
                    className="bg-blue-600 h-2 rounded-full transition-all"
                    style={{ width: `${status.system.memory.percent}%` }}
                  />
                </div>
              </div>

              <div>
                <div className="flex justify-between text-sm mb-1">
                  <span className="text-gray-600">Disk</span>
                  <span className="font-medium">
                    {status.system.disk.used_gb.toFixed(1)} / {status.system.disk.total_gb.toFixed(1)} GB
                  </span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div
                    className="bg-green-600 h-2 rounded-full transition-all"
                    style={{ width: `${status.system.disk.percent}%` }}
                  />
                </div>
              </div>

              <div className="pt-4 border-t border-gray-200">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-gray-600">Success Rate (7 days)</span>
                  <span className="font-medium text-green-600">
                    {stats?.success_rate?.toFixed(1) || 0}%
                  </span>
                </div>
              </div>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
