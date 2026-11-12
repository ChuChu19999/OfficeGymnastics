import { useAutoRefetchQuery } from '@/shared/model';
import { employeeKeys, employeesApi, type Employee } from '../api';

/** Поиск сотрудников по ФИО (от 3 символов). */
export const useEmployeeSearch = (searchFio: string, enabled = true) => {
  const canSearch = enabled && searchFio.trim().length >= 3;
  return useAutoRefetchQuery<Employee[]>(
    employeeKeys.search(searchFio.trim()),
    () => employeesApi.searchByFio(searchFio),
    {
      enabled: canSearch,
      refetchInterval: false,
      refetchOnWindowFocus: false,
    }
  );
};
