import { useAutoRefetchQuery } from '@/shared/model';
import { healthApi, healthKeys, type Health } from '../api';

/** Загружает статус работоспособности сервиса. */
export const useHealth = (enabled = true) => {
  return useAutoRefetchQuery<Health>(healthKeys.detail(), () => healthApi.get(), { enabled });
};
