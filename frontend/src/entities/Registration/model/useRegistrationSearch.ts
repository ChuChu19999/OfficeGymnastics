import { useAutoRefetchQuery } from '@/shared/model';
import {
  registrationKeys,
  registrationsApi,
  type Registration,
  type RegistrationListParams,
} from '../api';

/** Поиск активных регистраций по ФИО (для пикера исключений). */
export const useRegistrationSearch = (searchFio: string, enabled = true) => {
  const trimmed = searchFio.trim();
  const params: RegistrationListParams = {
    page: 1,
    page_size: 30,
    is_active: true,
    employee_full_name: trimmed,
    sort_by: 'employee_full_name',
    sort_order: 'asc',
  };

  const canSearch = enabled && trimmed.length >= 3;
  return useAutoRefetchQuery<Registration[]>(
    registrationKeys.list(params),
    async () => {
      const response = await registrationsApi.list(params);
      return response.items;
    },
    {
      enabled: canSearch,
      refetchInterval: false,
      refetchOnWindowFocus: false,
    }
  );
};
