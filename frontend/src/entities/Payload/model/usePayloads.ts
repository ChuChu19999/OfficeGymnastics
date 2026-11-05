import { useAutoRefetchQuery } from '@/shared/model';
import { payloadKeys, payloadsApi, type Payload, type PayloadListFilters } from '../api';

/** Загружает список уведомлений. */
export const usePayloads = (filters?: PayloadListFilters, enabled = true) => {
  return useAutoRefetchQuery<Payload[]>(
    payloadKeys.list(filters),
    () => payloadsApi.list(filters),
    { enabled }
  );
};
