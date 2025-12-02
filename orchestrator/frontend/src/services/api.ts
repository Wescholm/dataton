import axios from 'axios';
import type {
  Workflow,
  WorkflowListItem,
  WorkflowRun,
  WorkflowRunListItem,
  Schedule,
  ProcessLog,
  SystemStatus,
  Task
} from '../types';

const api = axios.create({
  baseURL: '/api',
  headers: {
    'Content-Type': 'application/json',
  },
});

// Workflows
export const getWorkflows = () =>
  api.get<WorkflowListItem[]>('/workflows').then(r => r.data);

export const getWorkflow = (id: number) =>
  api.get<Workflow>(`/workflows/${id}`).then(r => r.data);

export const createWorkflow = (data: Partial<Workflow>) =>
  api.post<Workflow>('/workflows', data).then(r => r.data);

export const updateWorkflow = (id: number, data: Partial<Workflow>) =>
  api.put<Workflow>(`/workflows/${id}`, data).then(r => r.data);

export const deleteWorkflow = (id: number) =>
  api.delete(`/workflows/${id}`).then(r => r.data);

export const runWorkflow = (id: number, config: Record<string, unknown> = {}) =>
  api.post<WorkflowRun>(`/workflows/${id}/run`, { config }).then(r => r.data);

// Tasks
export const createTask = (workflowId: number, data: Partial<Task>) =>
  api.post<Task>(`/workflows/${workflowId}/tasks`, data).then(r => r.data);

export const updateTask = (workflowId: number, taskId: number, data: Partial<Task>) =>
  api.put<Task>(`/workflows/${workflowId}/tasks/${taskId}`, data).then(r => r.data);

export const deleteTask = (workflowId: number, taskId: number) =>
  api.delete(`/workflows/${workflowId}/tasks/${taskId}`).then(r => r.data);

// Runs
export const getRuns = (params?: {
  workflow_id?: number;
  status?: string;
  skip?: number;
  limit?: number;
}) => api.get<WorkflowRunListItem[]>('/runs', { params }).then(r => r.data);

export const getRun = (id: number) =>
  api.get<WorkflowRun>(`/runs/${id}`).then(r => r.data);

export const cancelRun = (id: number) =>
  api.post(`/runs/${id}/cancel`).then(r => r.data);

export const getTaskLogs = (runId: number, taskRunId: number, params?: {
  stream?: string;
  skip?: number;
  limit?: number;
}) => api.get<ProcessLog[]>(`/runs/${runId}/tasks/${taskRunId}/logs`, { params }).then(r => r.data);

export const getRunStats = (days?: number) =>
  api.get('/runs/stats/summary', { params: { days } }).then(r => r.data);

// Schedules
export const getSchedules = (params?: { workflow_id?: number }) =>
  api.get<Schedule[]>('/schedules', { params }).then(r => r.data);

export const createSchedule = (data: Partial<Schedule>) =>
  api.post<Schedule>('/schedules', data).then(r => r.data);

export const updateSchedule = (id: number, data: Partial<Schedule>) =>
  api.put<Schedule>(`/schedules/${id}`, data).then(r => r.data);

export const deleteSchedule = (id: number) =>
  api.delete(`/schedules/${id}`).then(r => r.data);

export const toggleSchedule = (id: number) =>
  api.post(`/schedules/${id}/toggle`).then(r => r.data);

// System
export const getSystemStatus = () =>
  api.get<SystemStatus>('/system/status').then(r => r.data);

export const getProcesses = () =>
  api.get('/system/processes').then(r => r.data);

export const killProcess = (taskRunId: number) =>
  api.post(`/system/processes/${taskRunId}/kill`).then(r => r.data);

export default api;
