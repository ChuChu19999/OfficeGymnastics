import { axiosInstance } from '@/shared/config';

export type ScheduleMode = 'fixed_times' | 'interval';

export interface Schedule {
  id: string;
  payload_id: string;
  mode: ScheduleMode;
  fixed_times: string[];
  interval_minutes: number | null;
  workdays_only: boolean;
  work_start: string | null;
  work_end: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ScheduleCreate {
  payload_id: string;
  mode: ScheduleMode;
  fixed_times?: string[];
  interval_minutes?: number | null;
  workdays_only?: boolean;
  work_start?: string | null;
  work_end?: string | null;
  is_active?: boolean;
}

export interface ScheduleUpdate {
  payload_id?: string;
  mode?: ScheduleMode;
  fixed_times?: string[];
  interval_minutes?: number | null;
  workdays_only?: boolean;
  work_start?: string | null;
  work_end?: string | null;
  is_active?: boolean;
}

export interface ScheduleListFilters {
  kind_id?: string;
  payload_id?: string;
}

export const schedulesApi = {
  list: async (filters?: ScheduleListFilters): Promise<Schedule[]> => {
    const params: Record<string, string> = {};
    if (filters?.kind_id) {
      params.kind_id = filters.kind_id;
    }
    if (filters?.payload_id) {
      params.payload_id = filters.payload_id;
    }
    const response = await axiosInstance.get<Schedule[]>('/api/v1/schedules', {
      params: Object.keys(params).length ? params : undefined,
    });
    return response.data;
  },
  create: async (data: ScheduleCreate): Promise<Schedule> => {
    const response = await axiosInstance.post<Schedule>('/api/v1/schedules', data);
    return response.data;
  },
  update: async (id: string, data: ScheduleUpdate): Promise<Schedule> => {
    const response = await axiosInstance.patch<Schedule>(`/api/v1/schedules/${id}`, data);
    return response.data;
  },
  delete: async (id: string): Promise<void> => {
    await axiosInstance.delete(`/api/v1/schedules/${id}`);
  },
};
