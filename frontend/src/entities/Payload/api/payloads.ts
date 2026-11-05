import { axiosInstance } from '@/shared/config';

export interface Payload {
  id: string;
  kind_id: string;
  file_id: string | null;
  title: string;
  body: string;
  file_content_type: string | null;
  file_checksum: string | null;
  has_file: boolean;
  is_active: boolean;
  preview_url: string;
  created_at: string;
  updated_at: string;
}

export interface PayloadCreate {
  kind_id: string;
  title: string;
  body: string;
  is_active?: boolean;
}

export interface PayloadUpdate {
  title?: string;
  body?: string;
  is_active?: boolean;
}

export interface PayloadListFilters {
  kind_id?: string;
}

export const payloadsApi = {
  list: async (filters?: PayloadListFilters): Promise<Payload[]> => {
    const response = await axiosInstance.get<Payload[]>('/api/v1/payloads', {
      params: filters?.kind_id ? { kind_id: filters.kind_id } : undefined,
    });
    return response.data;
  },
  create: async (data: PayloadCreate): Promise<Payload> => {
    const response = await axiosInstance.post<Payload>('/api/v1/payloads', data);
    return response.data;
  },
  update: async (id: string, data: PayloadUpdate): Promise<Payload> => {
    const response = await axiosInstance.patch<Payload>(`/api/v1/payloads/${id}`, data);
    return response.data;
  },
  delete: async (id: string): Promise<void> => {
    await axiosInstance.delete(`/api/v1/payloads/${id}`);
  },
  uploadImage: async (id: string, file: File): Promise<Payload> => {
    const formData = new FormData();
    formData.append('file', file);
    const response = await axiosInstance.post<Payload>(`/api/v1/payloads/${id}/image`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
  },
  deleteImage: async (id: string): Promise<Payload> => {
    const response = await axiosInstance.delete<Payload>(`/api/v1/payloads/${id}/image`);
    return response.data;
  },
};
