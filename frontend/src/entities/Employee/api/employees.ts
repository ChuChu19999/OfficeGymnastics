import { axiosInstance } from '@/shared/config';

export interface Employee {
  full_name: string;
  ad_login: string | null;
  job_title: string | null;
  work_place: string | null;
  hash_md5: string | null;
}

export const employeesApi = {
  searchByFio: async (searchFio: string): Promise<Employee[]> => {
    const trimmed = searchFio.trim();
    if (trimmed.length < 3) {
      return [];
    }
    const response = await axiosInstance.get<Employee[]>('/api/v1/employees/search', {
      params: { search_fio: trimmed },
    });
    return response.data;
  },
};
