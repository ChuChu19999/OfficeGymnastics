import { axiosInstance } from '@/shared/config';

export interface Health {
  status: string;
  db_latency_ms: number | null;
}

export const healthApi = {
  get: async (): Promise<Health> => {
    const response = await axiosInstance.get<Health>('/api/v1/health');
    return response.data;
  },
};
