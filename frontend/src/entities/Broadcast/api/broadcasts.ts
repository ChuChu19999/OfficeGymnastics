import { axiosInstance } from '@/shared/config';

export interface BroadcastCreate {
  payload_id: string;
  priority?: string;
}

export interface BroadcastResponse {
  event_key: string;
  payload_id: string;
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
