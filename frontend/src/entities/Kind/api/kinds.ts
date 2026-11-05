import { axiosInstance } from '@/shared/config';

export interface Kind {
  id: string;
  code: string;
  name: string;
  description: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface KindCreate {
  code: string;
  name: string;
  description?: string | null;
  is_active?: boolean;
}

export interface KindUpdate {
  name?: string;
  description?: string | null;
  is_active?: boolean;
}

export const kindsApi = {
  list: async (): Promise<Kind[]> => {
    const response = await axiosInstance.get<Kind[]>('/api/v1/kinds');
    return response.data;
  },
  create: async (data: KindCreate): Promise<Kind> => {
    const response = await axiosInstance.post<Kind>('/api/v1/kinds', data);
    return response.data;
  },
  update: async (id: string, data: KindUpdate): Promise<Kind> => {
    const response = await axiosInstance.patch<Kind>(`/api/v1/kinds/${id}`, data);
    return response.data;
  },
  delete: async (id: string): Promise<void> => {
    await axiosInstance.delete(`/api/v1/kinds/${id}`);
  },
};
