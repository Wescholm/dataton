import { useEffect, useState } from 'react';
import { PlusIcon, TrashIcon, PlayIcon, PauseIcon } from '@heroicons/react/24/outline';
import Card, { CardHeader } from '../components/Card';
import Button from '../components/Button';
import Modal from '../components/Modal';
import { getSchedules, getWorkflows, createSchedule, deleteSchedule, toggleSchedule } from '../services/api';
import type { Schedule, WorkflowListItem } from '../types';
import { formatDate, formatRelativeTime } from '../utils/formatters';

interface ScheduleFormData {
  workflow_id: number | '';
  name: string;
  schedule_type: 'cron' | 'interval';
  cron_expression: string;
  interval_seconds: number;
  timezone: string;
}

const defaultForm: ScheduleFormData = {
  workflow_id: '',
  name: '',
  schedule_type: 'cron',
  cron_expression: '0 9 * * *',
  interval_seconds: 3600,
  timezone: 'UTC',
};

const CRON_PRESETS = [
  { label: 'Every minute', value: '* * * * *' },
  { label: 'Every hour', value: '0 * * * *' },
  { label: 'Every day at 9am', value: '0 9 * * *' },
  { label: 'Every day at midnight', value: '0 0 * * *' },
  { label: 'Every Monday at 9am', value: '0 9 * * 1' },
  { label: 'Every month on 1st', value: '0 0 1 * *' },
];

export default function Schedules() {
  const [schedules, setSchedules] = useState<Schedule[]>([]);
  const [workflows, setWorkflows] = useState<WorkflowListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState<ScheduleFormData>(defaultForm);
  const [creating, setCreating] = useState(false);

  const fetchData = async () => {
    try {
      const [schedulesData, workflowsData] = await Promise.all([
        getSchedules(),
        getWorkflows(),
      ]);
      setSchedules(schedulesData);
      setWorkflows(workflowsData);
    } catch (error) {
      console.error('Failed to fetch data:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleCreate = async () => {
    if (!form.workflow_id || !form.name.trim()) return;

    setCreating(true);
    try {
      await createSchedule({
        workflow_id: form.workflow_id as number,
        name: form.name,
        schedule_type: form.schedule_type,
        cron_expression: form.schedule_type === 'cron' ? form.cron_expression : undefined,
        interval_seconds: form.schedule_type === 'interval' ? form.interval_seconds : undefined,
        timezone: form.timezone,
        is_active: true,
      });
      setModalOpen(false);
      setForm(defaultForm);
      fetchData();
    } catch (error) {
      console.error('Failed to create schedule:', error);
    } finally {
      setCreating(false);
    }
  };

  const handleToggle = async (id: number) => {
    try {
      await toggleSchedule(id);
      setSchedules(
        schedules.map((s) =>
          s.id === id ? { ...s, is_active: !s.is_active } : s
        )
      );
    } catch (error) {
      console.error('Failed to toggle schedule:', error);
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm('Delete this schedule?')) return;

    try {
      await deleteSchedule(id);
      setSchedules(schedules.filter((s) => s.id !== id));
    } catch (error) {
      console.error('Failed to delete schedule:', error);
    }
  };

  if (loading) {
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
          <h1 className="text-2xl font-bold text-gray-900">Schedules</h1>
          <p className="text-gray-500 mt-1">Automate workflow executions</p>
        </div>
        <Button onClick={() => setModalOpen(true)}>
          <PlusIcon className="h-5 w-5 mr-2" />
          New Schedule
        </Button>
      </div>

      {schedules.length === 0 ? (
        <Card>
          <div className="text-center py-12">
            <h3 className="text-lg font-medium text-gray-900 mb-2">No schedules yet</h3>
            <p className="text-gray-500 mb-4">
              Create a schedule to automatically run your workflows
            </p>
            <Button onClick={() => setModalOpen(true)}>
              <PlusIcon className="h-5 w-5 mr-2" />
              Create Schedule
            </Button>
          </div>
        </Card>
      ) : (
        <Card padding={false}>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Name
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Workflow
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Schedule
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Next Run
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Last Run
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Status
                  </th>
                  <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="bg-white divide-y divide-gray-200">
                {schedules.map((schedule) => (
                  <tr key={schedule.id} className="hover:bg-gray-50">
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span className="font-medium text-gray-900">{schedule.name}</span>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span className="text-gray-600">{schedule.workflow_name}</span>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span className="font-mono text-sm text-gray-600">
                        {schedule.schedule_type === 'cron'
                          ? schedule.cron_expression
                          : `Every ${schedule.interval_seconds}s`}
                      </span>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                      {schedule.next_run_at
                        ? formatRelativeTime(schedule.next_run_at)
                        : '-'}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                      {schedule.last_run_at
                        ? formatRelativeTime(schedule.last_run_at)
                        : 'Never'}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span
                        className={`px-2 py-1 text-xs font-medium rounded-full ${
                          schedule.is_active
                            ? 'bg-green-100 text-green-800'
                            : 'bg-gray-100 text-gray-800'
                        }`}
                      >
                        {schedule.is_active ? 'Active' : 'Paused'}
                      </span>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-right">
                      <div className="flex items-center justify-end gap-2">
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => handleToggle(schedule.id)}
                        >
                          {schedule.is_active ? (
                            <PauseIcon className="h-4 w-4" />
                          ) : (
                            <PlayIcon className="h-4 w-4" />
                          )}
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          className="text-red-600 hover:bg-red-50"
                          onClick={() => handleDelete(schedule.id)}
                        >
                          <TrashIcon className="h-4 w-4" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Create Modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title="Create Schedule"
        size="lg"
      >
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Workflow
            </label>
            <select
              value={form.workflow_id}
              onChange={(e) =>
                setForm({ ...form, workflow_id: Number(e.target.value) || '' })
              }
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500"
            >
              <option value="">Select a workflow...</option>
              {workflows.map((wf) => (
                <option key={wf.id} value={wf.id}>
                  {wf.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Name
            </label>
            <input
              type="text"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500"
              placeholder="daily-run"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Schedule Type
            </label>
            <div className="flex gap-4">
              <label className="flex items-center">
                <input
                  type="radio"
                  value="cron"
                  checked={form.schedule_type === 'cron'}
                  onChange={() => setForm({ ...form, schedule_type: 'cron' })}
                  className="mr-2"
                />
                Cron
              </label>
              <label className="flex items-center">
                <input
                  type="radio"
                  value="interval"
                  checked={form.schedule_type === 'interval'}
                  onChange={() => setForm({ ...form, schedule_type: 'interval' })}
                  className="mr-2"
                />
                Interval
              </label>
            </div>
          </div>

          {form.schedule_type === 'cron' ? (
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Cron Expression
              </label>
              <input
                type="text"
                value={form.cron_expression}
                onChange={(e) => setForm({ ...form, cron_expression: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 font-mono"
                placeholder="0 9 * * *"
              />
              <div className="mt-2 flex flex-wrap gap-2">
                {CRON_PRESETS.map((preset) => (
                  <button
                    key={preset.value}
                    type="button"
                    onClick={() => setForm({ ...form, cron_expression: preset.value })}
                    className="px-2 py-1 text-xs bg-gray-100 hover:bg-gray-200 rounded"
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Interval (seconds)
              </label>
              <input
                type="number"
                value={form.interval_seconds}
                onChange={(e) =>
                  setForm({ ...form, interval_seconds: Number(e.target.value) })
                }
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500"
                min={60}
              />
              <p className="text-sm text-gray-500 mt-1">
                {form.interval_seconds >= 3600
                  ? `Every ${(form.interval_seconds / 3600).toFixed(1)} hours`
                  : `Every ${(form.interval_seconds / 60).toFixed(0)} minutes`}
              </p>
            </div>
          )}

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Timezone
            </label>
            <select
              value={form.timezone}
              onChange={(e) => setForm({ ...form, timezone: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500"
            >
              <option value="UTC">UTC</option>
              <option value="America/New_York">Eastern Time</option>
              <option value="America/Los_Angeles">Pacific Time</option>
              <option value="Europe/London">London</option>
              <option value="Europe/Paris">Paris</option>
              <option value="Asia/Tokyo">Tokyo</option>
            </select>
          </div>

          <div className="flex justify-end gap-3 pt-4">
            <Button variant="secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button
              onClick={handleCreate}
              loading={creating}
              disabled={!form.workflow_id || !form.name.trim()}
            >
              Create Schedule
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
