import { apiClient } from "@/services/api";
import type {
  Task,
  TaskCreateRequest,
  TaskDependencyCreateRequest,
  TaskListResponse,
  TaskStatus,
  TaskUpdateRequest,
} from "@/types/task";

export interface GoalTaskFilters {
  milestone_id?: string;
  unassigned?: boolean;
  status?: TaskStatus | "";
}

export const taskService = {
  async getTasksByGoal(goalId: string, filters?: GoalTaskFilters): Promise<TaskListResponse> {
    const params: Record<string, string | boolean> = {};
    if (filters?.milestone_id) {
      params.milestone_id = filters.milestone_id;
    }
    if (filters?.unassigned) {
      params.unassigned = true;
    }
    if (filters?.status) {
      params.status = filters.status;
    }
    const { data } = await apiClient.get<TaskListResponse>(`/goals/${goalId}/tasks`, { params });
    return data;
  },

  async createTask(goalId: string, payload: TaskCreateRequest): Promise<Task> {
    const { data } = await apiClient.post<Task>(`/goals/${goalId}/tasks`, payload);
    return data;
  },

  async getTaskById(taskId: string): Promise<Task> {
    const { data } = await apiClient.get<Task>(`/tasks/${taskId}`);
    return data;
  },

  async updateTask(taskId: string, payload: TaskUpdateRequest): Promise<Task> {
    const { data } = await apiClient.patch<Task>(`/tasks/${taskId}`, payload);
    return data;
  },

  async deleteTask(taskId: string): Promise<void> {
    await apiClient.delete(`/tasks/${taskId}`);
  },

  async addDependency(taskId: string, payload: TaskDependencyCreateRequest): Promise<Task> {
    const { data } = await apiClient.post<Task>(`/tasks/${taskId}/dependencies`, payload);
    return data;
  },

  async removeDependency(taskId: string, predecessorTaskId: string): Promise<void> {
    await apiClient.delete(`/tasks/${taskId}/dependencies/${predecessorTaskId}`);
  },
};
