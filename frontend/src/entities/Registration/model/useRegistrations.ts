import { useAutoRefetchQuery } from '@/shared/model';
import {
  registrationKeys,
  registrationsApi,
  type RegistrationListParams,
  type RegistrationListResponse,
} from '../api';

/** Загружает страницу регистраций агентов. */
export const useRegistrations = (params: RegistrationListParams, enabled = true) => {
  return useAutoRefetchQuery<RegistrationListResponse>(
    registrationKeys.list(params),
    () => registrationsApi.list(params),
    { enabled }
  );
};
