import { useMemo, useCallback } from 'react';
import ReactFlow, {
  Node,
  Edge,
  Background,
  Controls,
  MiniMap,
  useNodesState,
  useEdgesState,
} from 'react-flow-renderer';
import type { Task, TaskRun, RunStatus } from '../types';

interface DAGViewerProps {
  tasks: Task[];
  taskRuns?: TaskRun[];
  onTaskClick?: (task: Task) => void;
}

const statusColors: Record<RunStatus | 'default', { bg: string; border: string }> = {
  pending: { bg: '#f3f4f6', border: '#9ca3af' },
  running: { bg: '#dbeafe', border: '#3b82f6' },
  success: { bg: '#dcfce7', border: '#22c55e' },
  failed: { bg: '#fee2e2', border: '#ef4444' },
  cancelled: { bg: '#fef3c7', border: '#f59e0b' },
  skipped: { bg: '#f3f4f6', border: '#6b7280' },
  retrying: { bg: '#ffedd5', border: '#f97316' },
  default: { bg: '#ffffff', border: '#e5e7eb' },
};

export default function DAGViewer({ tasks, taskRuns = [], onTaskClick }: DAGViewerProps) {
  const taskRunMap = useMemo(() => {
    const map = new Map<number, TaskRun>();
    taskRuns.forEach(tr => map.set(tr.task_id, tr));
    return map;
  }, [taskRuns]);

  const { nodes: initialNodes, edges: initialEdges } = useMemo(() => {
    // Calculate positions using a simple layered layout
    const taskById = new Map(tasks.map(t => [t.id, t]));
    const inDegree = new Map<number, number>();
    const layers = new Map<number, number>();

    tasks.forEach(t => {
      inDegree.set(t.id, t.dependency_ids.length);
    });

    // Assign layers using topological sort
    let currentLayer = 0;
    let remaining = [...tasks];

    while (remaining.length > 0) {
      const currentLayerTasks = remaining.filter(t =>
        t.dependency_ids.every(depId => layers.has(depId))
      );

      if (currentLayerTasks.length === 0) break;

      currentLayerTasks.forEach(t => layers.set(t.id, currentLayer));
      remaining = remaining.filter(t => !layers.has(t.id));
      currentLayer++;
    }

    // Group tasks by layer
    const layerGroups = new Map<number, Task[]>();
    tasks.forEach(t => {
      const layer = layers.get(t.id) || 0;
      if (!layerGroups.has(layer)) layerGroups.set(layer, []);
      layerGroups.get(layer)!.push(t);
    });

    // Create nodes with calculated positions
    const nodes: Node[] = tasks.map(task => {
      const layer = layers.get(task.id) || 0;
      const layerTasks = layerGroups.get(layer) || [];
      const indexInLayer = layerTasks.indexOf(task);
      const taskRun = taskRunMap.get(task.id);
      const status = taskRun?.status || 'default';
      const colors = statusColors[status];

      return {
        id: String(task.id),
        position: {
          x: task.position_x || layer * 250 + 50,
          y: task.position_y || indexInLayer * 100 + 50,
        },
        data: {
          label: (
            <div className="p-2 text-center">
              <div className="font-medium text-sm">{task.name}</div>
              {taskRun && (
                <div className="text-xs mt-1 text-gray-600">
                  {taskRun.duration ? `${taskRun.duration.toFixed(1)}s` : status}
                </div>
              )}
            </div>
          ),
        },
        style: {
          backgroundColor: colors.bg,
          border: `2px solid ${colors.border}`,
          borderRadius: '8px',
          minWidth: '150px',
        },
      };
    });

    // Create edges
    const edges: Edge[] = [];
    tasks.forEach(task => {
      task.dependency_ids.forEach(depId => {
        edges.push({
          id: `${depId}-${task.id}`,
          source: String(depId),
          target: String(task.id),
          animated: taskRunMap.get(task.id)?.status === 'running',
          style: { stroke: '#9ca3af', strokeWidth: 2 },
          type: 'smoothstep',
        });
      });
    });

    return { nodes, edges };
  }, [tasks, taskRunMap]);

  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);

  const handleNodeClick = useCallback((event: React.MouseEvent, node: Node) => {
    const task = tasks.find(t => String(t.id) === node.id);
    if (task && onTaskClick) {
      onTaskClick(task);
    }
  }, [tasks, onTaskClick]);

  if (tasks.length === 0) {
    return (
      <div className="h-64 flex items-center justify-center text-gray-500 bg-gray-50 rounded-lg">
        No tasks in this workflow
      </div>
    );
  }

  return (
    <div className="h-96 bg-gray-50 rounded-lg border border-gray-200">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onNodeClick={handleNodeClick}
        fitView
        attributionPosition="bottom-left"
      >
        <Background color="#e5e7eb" gap={16} />
        <Controls />
        <MiniMap
          nodeColor={(node) => {
            const task = tasks.find(t => String(t.id) === node.id);
            const taskRun = task ? taskRunMap.get(task.id) : undefined;
            const status = taskRun?.status || 'default';
            return statusColors[status].border;
          }}
        />
      </ReactFlow>
    </div>
  );
}
