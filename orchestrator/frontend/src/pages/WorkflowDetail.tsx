import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { PlusIcon, PlayIcon, TrashIcon, ArrowLeftIcon } from '@heroicons/react/24/outline';
import Card, { CardHeader } from '../components/Card';
import Button from '../components/Button';
import Modal from '../components/Modal';
import DAGViewer from '../components/DAGViewer';
import { getWorkflow, updateWorkflow, createTask, updateTask, deleteTask, runWorkflow } from '../services/api';
import type { Workflow, Task, TaskType } from '../types';

const TASK_TYPES: { value: TaskType; label: string }[] = [
  { value: 'python_script', label: 'Python Script' },
  { value: 'shell_command', label: 'Shell Command' },
  { value: 'python_function', label: 'Python Function' },
];

interface TaskFormData {
  name: string;
  description: string;
  task_type: TaskType;
  command: string;
  script_path: string;
  working_dir: string;
  args: string;
  timeout: number;
  max_retries: number;
  dependency_ids: number[];
}

const defaultTaskForm: TaskFormData = {
  name: '',
  description: '',
  task_type: 'python_script',
  command: '',
  script_path: '',
  working_dir: '',
  args: '',
  timeout: 3600,
  max_retries: 3,
  dependency_ids: [],
};

export default function WorkflowDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [workflow, setWorkflow] = useState<Workflow | null>(null);
  const [loading, setLoading] = useState(true);
  const [taskModalOpen, setTaskModalOpen] = useState(false);
  const [editingTask, setEditingTask] = useState<Task | null>(null);
  const [taskForm, setTaskForm] = useState<TaskFormData>(defaultTaskForm);
  const [saving, setSaving] = useState(false);

  const fetchWorkflow = async () => {
    try {
      const data = await getWorkflow(Number(id));
      setWorkflow(data);
    } catch (error) {
      console.error('Failed to fetch workflow:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchWorkflow();
  }, [id]);

  const handleRun = async () => {
    try {
      const run = await runWorkflow(Number(id));
      navigate(`/runs/${run.id}`);
    } catch (error) {
      console.error('Failed to run workflow:', error);
    }
  };

  const openTaskModal = (task?: Task) => {
    if (task) {
      setEditingTask(task);
      setTaskForm({
        name: task.name,
        description: task.description || '',
        task_type: task.task_type,
        command: task.command || '',
        script_path: task.script_path || '',
        working_dir: task.working_dir || '',
        args: task.args.join(' '),
        timeout: task.timeout,
        max_retries: task.max_retries,
        dependency_ids: task.dependency_ids,
      });
    } else {
      setEditingTask(null);
      setTaskForm(defaultTaskForm);
    }
    setTaskModalOpen(true);
  };

  const handleSaveTask = async () => {
    if (!workflow || !taskForm.name.trim()) return;

    setSaving(true);
    try {
      const taskData = {
        name: taskForm.name,
        description: taskForm.description || undefined,
        task_type: taskForm.task_type,
        command: taskForm.task_type === 'shell_command' ? taskForm.command : undefined,
        script_path: taskForm.task_type === 'python_script' ? taskForm.script_path : undefined,
        working_dir: taskForm.working_dir || undefined,
        args: taskForm.args.split(' ').filter(Boolean),
        timeout: taskForm.timeout,
        max_retries: taskForm.max_retries,
        dependency_ids: taskForm.dependency_ids,
      };

      if (editingTask) {
        await updateTask(workflow.id, editingTask.id, taskData);
      } else {
        await createTask(workflow.id, taskData);
      }

      setTaskModalOpen(false);
      fetchWorkflow();
    } catch (error) {
      console.error('Failed to save task:', error);
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteTask = async (taskId: number) => {
    if (!workflow || !confirm('Delete this task?')) return;

    try {
      await deleteTask(workflow.id, taskId);
      fetchWorkflow();
    } catch (error) {
      console.error('Failed to delete task:', error);
    }
  };

  const handleToggleActive = async () => {
    if (!workflow) return;

    try {
      await updateWorkflow(workflow.id, { is_active: !workflow.is_active });
      setWorkflow({ ...workflow, is_active: !workflow.is_active });
    } catch (error) {
      console.error('Failed to update workflow:', error);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600"></div>
      </div>
    );
  }

  if (!workflow) {
    return (
      <div className="text-center py-12">
        <p className="text-gray-500">Workflow not found</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-4">
          <Button variant="ghost" onClick={() => navigate('/workflows')}>
            <ArrowLeftIcon className="h-5 w-5" />
          </Button>
          <div>
            <h1 className="text-2xl font-bold text-gray-900">{workflow.name}</h1>
            {workflow.description && (
              <p className="text-gray-500 mt-1">{workflow.description}</p>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="secondary" onClick={handleToggleActive}>
            {workflow.is_active ? 'Deactivate' : 'Activate'}
          </Button>
          <Button
            onClick={handleRun}
            disabled={!workflow.is_active || workflow.tasks.length === 0}
          >
            <PlayIcon className="h-5 w-5 mr-2" />
            Run Workflow
          </Button>
        </div>
      </div>

      {/* DAG Visualization */}
      <Card>
        <CardHeader
          title="Workflow DAG"
          subtitle={`${workflow.tasks.length} tasks`}
          action={
            <Button size="sm" onClick={() => openTaskModal()}>
              <PlusIcon className="h-4 w-4 mr-1" />
              Add Task
            </Button>
          }
        />
        <DAGViewer
          tasks={workflow.tasks}
          onTaskClick={(task) => openTaskModal(task)}
        />
      </Card>

      {/* Tasks List */}
      <Card>
        <CardHeader title="Tasks" />
        {workflow.tasks.length === 0 ? (
          <div className="text-center py-8 text-gray-500">
            <p>No tasks yet. Add your first task to build the workflow.</p>
          </div>
        ) : (
          <div className="space-y-3">
            {workflow.tasks.map((task) => (
              <div
                key={task.id}
                className="flex items-center justify-between p-4 bg-gray-50 rounded-lg"
              >
                <div>
                  <h4 className="font-medium text-gray-900">{task.name}</h4>
                  <div className="flex items-center gap-2 mt-1 text-sm text-gray-500">
                    <span className="px-2 py-0.5 bg-gray-200 rounded text-xs">
                      {task.task_type.replace('_', ' ')}
                    </span>
                    {task.dependency_ids.length > 0 && (
                      <span>
                        Depends on: {task.dependency_ids
                          .map(id => workflow.tasks.find(t => t.id === id)?.name)
                          .filter(Boolean)
                          .join(', ')}
                      </span>
                    )}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Button size="sm" variant="secondary" onClick={() => openTaskModal(task)}>
                    Edit
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="text-red-600 hover:bg-red-50"
                    onClick={() => handleDeleteTask(task.id)}
                  >
                    <TrashIcon className="h-4 w-4" />
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Task Modal */}
      <Modal
        open={taskModalOpen}
        onClose={() => setTaskModalOpen(false)}
        title={editingTask ? 'Edit Task' : 'Add Task'}
        size="lg"
      >
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Name
              </label>
              <input
                type="text"
                value={taskForm.name}
                onChange={(e) => setTaskForm({ ...taskForm, name: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500"
                placeholder="task-name"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Type
              </label>
              <select
                value={taskForm.task_type}
                onChange={(e) => setTaskForm({ ...taskForm, task_type: e.target.value as TaskType })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500"
              >
                {TASK_TYPES.map((type) => (
                  <option key={type.value} value={type.value}>
                    {type.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Description
            </label>
            <input
              type="text"
              value={taskForm.description}
              onChange={(e) => setTaskForm({ ...taskForm, description: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500"
              placeholder="What does this task do?"
            />
          </div>

          {taskForm.task_type === 'shell_command' && (
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Command
              </label>
              <input
                type="text"
                value={taskForm.command}
                onChange={(e) => setTaskForm({ ...taskForm, command: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 font-mono"
                placeholder="python script.py --arg value"
              />
            </div>
          )}

          {taskForm.task_type === 'python_script' && (
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Script Path
              </label>
              <input
                type="text"
                value={taskForm.script_path}
                onChange={(e) => setTaskForm({ ...taskForm, script_path: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 font-mono"
                placeholder="/path/to/script.py"
              />
            </div>
          )}

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Working Directory
              </label>
              <input
                type="text"
                value={taskForm.working_dir}
                onChange={(e) => setTaskForm({ ...taskForm, working_dir: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 font-mono"
                placeholder="/path/to/dir"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Arguments
              </label>
              <input
                type="text"
                value={taskForm.args}
                onChange={(e) => setTaskForm({ ...taskForm, args: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 font-mono"
                placeholder="--arg1 value1 --arg2 value2"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Timeout (seconds)
              </label>
              <input
                type="number"
                value={taskForm.timeout}
                onChange={(e) => setTaskForm({ ...taskForm, timeout: Number(e.target.value) })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Max Retries
              </label>
              <input
                type="number"
                value={taskForm.max_retries}
                onChange={(e) => setTaskForm({ ...taskForm, max_retries: Number(e.target.value) })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500"
              />
            </div>
          </div>

          {workflow.tasks.length > 0 && (
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Dependencies
              </label>
              <div className="flex flex-wrap gap-2">
                {workflow.tasks
                  .filter((t) => t.id !== editingTask?.id)
                  .map((task) => (
                    <label
                      key={task.id}
                      className="inline-flex items-center px-3 py-1 border border-gray-300 rounded-lg cursor-pointer hover:bg-gray-50"
                    >
                      <input
                        type="checkbox"
                        checked={taskForm.dependency_ids.includes(task.id)}
                        onChange={(e) => {
                          if (e.target.checked) {
                            setTaskForm({
                              ...taskForm,
                              dependency_ids: [...taskForm.dependency_ids, task.id],
                            });
                          } else {
                            setTaskForm({
                              ...taskForm,
                              dependency_ids: taskForm.dependency_ids.filter((id) => id !== task.id),
                            });
                          }
                        }}
                        className="mr-2"
                      />
                      <span className="text-sm">{task.name}</span>
                    </label>
                  ))}
              </div>
            </div>
          )}

          <div className="flex justify-end gap-3 pt-4">
            <Button variant="secondary" onClick={() => setTaskModalOpen(false)}>
              Cancel
            </Button>
            <Button onClick={handleSaveTask} loading={saving} disabled={!taskForm.name.trim()}>
              {editingTask ? 'Update Task' : 'Add Task'}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
