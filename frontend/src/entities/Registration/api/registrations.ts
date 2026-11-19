import { axiosInstance } from '@/shared/config';

export interface Registration {
  id: string;
  username: string;
  hostname: string;
  callback_base_url: string;
  last_seen_at: string;
  created_at: string;
  is_active: boolean;
  employee_full_name: string;
  employee_department: string | null;
  employee_division: string | null;
}

export interface RegistrationListResponse {
  items: Registration[];
  total: number;
  page: number;
  page_size: number;
}

export interface RegistrationListParams {
  page?: number;
  page_size?: number;
  username?: string;
  hostname?: string;
  callback_base_url?: string;
  is_active?: boolean | null;
  employee_full_name?: string;
  employee_department?: string;
  employee_division?: string;
  sort_by?: string;
  sort_order?: 'asc' | 'desc';
}

export interface RegistrationUpdate {
  is_active: boolean;
}

export const registrationsApi = {
  list: async (params: RegistrationListParams): Promise<RegistrationListResponse> => {
    const response = await axiosInstance.get<RegistrationListResponse>('/api/v1/registrations', {
      params: {
        ...params,
        is_active: params.is_active === null ? undefined : params.is_active,
      },
    });
    return response.data;
  },
  search: async (searchFio: string): Promise<Registration[]> => {
    const response = await axiosInstance.get<Registration[]>('/api/v1/registrations/search', {
      params: { search_fio: searchFio },
    });
    return response.data;
  },
  update: async (id: string, data: RegistrationUpdate): Promise<Registration> => {
    const response = await axiosInstance.patch<Registration>(`/api/v1/registrations/${id}`, data);
    return response.data;
  },
};
