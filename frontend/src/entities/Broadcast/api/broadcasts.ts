import { axiosInstance } from '@/shared/config';

export interface BroadcastCreate {
  kind_code: string;
  payload_id?: string | null;
  priority?: string;
}

export interface BroadcastResponse {
  event_key: string;
  kind_code: string;
  targeted: number;
  delivered: number;
  pending: number;
  server_time: string;
}

export const broadcastsApi = {
  create: async (data: BroadcastCreate): Promise<BroadcastResponse> => {
    const response = await axiosInstance.post<BroadcastResponse>('/api/v1/broadcasts', data);
    return response.data;
  },
};
