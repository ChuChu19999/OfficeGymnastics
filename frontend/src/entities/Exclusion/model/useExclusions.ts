import { useAutoRefetchQuery } from '@/shared/model';
import { exclusionKeys, exclusionsApi, type Exclusion, type ExclusionListFilters } from '../api';

/** Загружает список исключений. */
export const useExclusions = (filters?: ExclusionListFilters, enabled = true) => {
  return useAutoRefetchQuery<Exclusion[]>(
    exclusionKeys.list(filters),
    () => exclusionsApi.list(filters),
    { enabled }
  );
};
