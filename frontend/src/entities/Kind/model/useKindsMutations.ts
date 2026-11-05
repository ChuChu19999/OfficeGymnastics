import { notify } from '@/shared/lib/notify';
import { useAutoInvalidateMutation } from '@/shared/model';
import { kindKeys, kindsApi, type Kind, type KindCreate, type KindUpdate } from '../api';

/** Создаёт вид уведомления. */
export const useCreateKind = () => {
  return useAutoInvalidateMutation<Kind, unknown, KindCreate>(
    data => kindsApi.create(data),
    [kindKeys.all],
    {
      onSuccess: () => {
        notify.success('Вид уведомления добавлен');
      },
    }
  );
};

/** Обновляет вид уведомления. */
export const useUpdateKind = () => {
  return useAutoInvalidateMutation<Kind, unknown, { id: string; data: KindUpdate }>(
    ({ id, data }) => kindsApi.update(id, data),
    [kindKeys.all],
    {
      onSuccess: () => {
        notify.success('Вид уведомления обновлён');
      },
    }
  );
};

/** Удаляет вид уведомления. */
export const useDeleteKind = () => {
  return useAutoInvalidateMutation<void, unknown, string>(
    id => kindsApi.delete(id),
    [kindKeys.all],
    {
      onSuccess: () => {
        notify.success('Вид уведомления удалён');
      },
    }
  );
};
