import { axiosInstance } from '@/shared/config';

export interface Exclusion {
  id: string;
  payload_id: string | null;
  username: string | null;
  hostname: string | null;
  reason: string | null;
  created_at: string;
  updated_at: string;
}

export interface ExclusionCreate {
  payload_id?: string | null;
  username?: string | null;
  hostname?: string | null;
  reason?: string | null;
}

export interface ExclusionUpdate {
  payload_id?: string | null;
  username?: string | null;
  hostname?: string | null;
  reason?: string | null;
}

export interface ExclusionListFilters {
  payload_id?: string;
}

export const exclusionsApi = {
  list: async (filters?: ExclusionListFilters): Promise<Exclusion[]> => {
    const response = await axiosInstance.get<Exclusion[]>('/api/v1/exclusions', {
      params: filters?.payload_id ? { payload_id: filters.payload_id } : undefined,
    });
    return response.data;
  },
  create: async (data: ExclusionCreate): Promise<Exclusion> => {
    const response = await axiosInstance.post<Exclusion>('/api/v1/exclusions', data);
    return response.data;
  },
  update: async (id: string, data: ExclusionUpdate): Promise<Exclusion> => {
    const response = await axiosInstance.patch<Exclusion>(`/api/v1/exclusions/${id}`, data);
    return response.data;
  },
  delete: async (id: string): Promise<void> => {
    await axiosInstance.delete(`/api/v1/exclusions/${id}`);
  },
};
