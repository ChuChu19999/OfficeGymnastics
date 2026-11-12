import { notify } from '@/shared/lib/notify';
import { useAutoInvalidateMutation } from '@/shared/model';
import {
  registrationKeys,
  registrationsApi,
  type Registration,
  type RegistrationUpdate,
} from '../api';

/** Меняет активность регистрации агента. */
export const useUpdateRegistration = () => {
  return useAutoInvalidateMutation<Registration, unknown, { id: string; data: RegistrationUpdate }>(
    ({ id, data }) => registrationsApi.update(id, data),
    [registrationKeys.all],
    {
      onSuccess: data => {
        notify.success(data.is_active ? 'Регистрация активирована' : 'Регистрация деактивирована');
      },
    }
  );
};
