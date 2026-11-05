import { notify } from '@/shared/lib/notify';
import { useAutoInvalidateMutation } from '@/shared/model';
import {
  exclusionKeys,
  exclusionsApi,
  type Exclusion,
  type ExclusionCreate,
  type ExclusionUpdate,
} from '../api';

/** Создаёт исключение. */
export const useCreateExclusion = () => {
  return useAutoInvalidateMutation<Exclusion, unknown, ExclusionCreate>(
    data => exclusionsApi.create(data),
    [exclusionKeys.all],
    {
      onSuccess: () => {
        notify.success('Исключение добавлено');
      },
    }
  );
};

/** Обновляет исключение. */
export const useUpdateExclusion = () => {
  return useAutoInvalidateMutation<Exclusion, unknown, { id: string; data: ExclusionUpdate }>(
    ({ id, data }) => exclusionsApi.update(id, data),
    [exclusionKeys.all],
    {
      onSuccess: () => {
        notify.success('Исключение обновлено');
      },
    }
  );
};

/** Удаляет исключение. */
export const useDeleteExclusion = () => {
  return useAutoInvalidateMutation<void, unknown, string>(
    id => exclusionsApi.delete(id),
    [exclusionKeys.all],
    {
      onSuccess: () => {
        notify.success('Исключение удалено');
      },
    }
  );
};
