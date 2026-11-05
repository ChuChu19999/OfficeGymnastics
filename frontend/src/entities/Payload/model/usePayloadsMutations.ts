import { notify } from '@/shared/lib/notify';
import { useAutoInvalidateMutation } from '@/shared/model';
import {
  payloadKeys,
  payloadsApi,
  type Payload,
  type PayloadCreate,
  type PayloadUpdate,
} from '../api';

/** Создаёт уведомление. */
export const useCreatePayload = () => {
  return useAutoInvalidateMutation<Payload, unknown, PayloadCreate>(
    data => payloadsApi.create(data),
    [payloadKeys.all],
    {
      onSuccess: () => {
        notify.success('Уведомление добавлено');
      },
    }
  );
};

/** Обновляет уведомление. */
export const useUpdatePayload = () => {
  return useAutoInvalidateMutation<Payload, unknown, { id: string; data: PayloadUpdate }>(
    ({ id, data }) => payloadsApi.update(id, data),
    [payloadKeys.all],
    {
      onSuccess: () => {
        notify.success('Уведомление обновлено');
      },
    }
  );
};

/** Удаляет уведомление. */
export const useDeletePayload = () => {
  return useAutoInvalidateMutation<void, unknown, string>(
    id => payloadsApi.delete(id),
    [payloadKeys.all],
    {
      onSuccess: () => {
        notify.success('Уведомление удалено');
      },
    }
  );
};

/** Загружает изображение к уведомлению. */
export const useUploadPayloadImage = () => {
  return useAutoInvalidateMutation<Payload, unknown, { id: string; file: File }>(
    ({ id, file }) => payloadsApi.uploadImage(id, file),
    [payloadKeys.all],
    {
      onSuccess: () => {
        notify.success('Изображение загружено');
      },
    }
  );
};
