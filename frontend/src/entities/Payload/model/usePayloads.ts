import { useAutoRefetchQuery } from '@/shared/model';
import { payloadKeys, payloadsApi, type Payload } from '../api';

/** Загружает список уведомлений. */
export const usePayloads = (enabled = true) => {
  return useAutoRefetchQuery<Payload[]>(payloadKeys.list(), () => payloadsApi.list(), {
    enabled,
  });
};
