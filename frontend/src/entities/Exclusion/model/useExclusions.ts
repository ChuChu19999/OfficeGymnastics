import { useAutoRefetchQuery } from '@/shared/model';
import { exclusionKeys, exclusionsApi, type Exclusion } from '../api';

/** Загружает список исключений. */
export const useExclusions = (enabled = true) => {
  return useAutoRefetchQuery<Exclusion[]>(exclusionKeys.list(), () => exclusionsApi.list(), {
    enabled,
  });
};
