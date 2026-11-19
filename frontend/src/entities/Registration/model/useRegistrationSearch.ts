import { useAutoRefetchQuery } from '@/shared/model';
import { registrationKeys, registrationsApi, type Registration } from '../api';

/** Поиск регистраций по ФИО через /registrations/search (все совпадения, без пагинации). */
export const useRegistrationSearch = (searchFio: string, enabled = true) => {
  const trimmed = searchFio.trim();
  const canSearch = enabled && trimmed.length >= 3;
  return useAutoRefetchQuery<Registration[]>(
    registrationKeys.search(trimmed),
    () => registrationsApi.search(trimmed),
    {
      enabled: canSearch,
      refetchInterval: false,
      refetchOnWindowFocus: false,
    }
  );
};
