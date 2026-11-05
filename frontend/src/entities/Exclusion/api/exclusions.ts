import { axiosInstance } from '@/shared/config';

export interface Exclusion {
  id: string;
  kind_id: string | null;
  username: string | null;
  hostname: string | null;
  reason: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ExclusionCreate {
  kind_id?: string | null;
  username?: string | null;
  hostname?: string | null;
  reason?: string | null;
  is_active?: boolean;
}

export interface ExclusionUpdate {
  kind_id?: string | null;
  username?: string | null;
  hostname?: string | null;
  reason?: string | null;
  is_active?: boolean;
}

export const exclusionsApi = {
  list: async (): Promise<Exclusion[]> => {
    const response = await axiosInstance.get<Exclusion[]>('/api/v1/exclusions');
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
