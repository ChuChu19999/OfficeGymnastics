import { useAutoRefetchQuery } from '@/shared/model';
import { kindKeys, kindsApi, type Kind } from '../api';

/** Загружает список видов уведомлений. */
export const useKinds = (enabled = true) => {
  return useAutoRefetchQuery<Kind[]>(kindKeys.list(), () => kindsApi.list(), { enabled });
};
