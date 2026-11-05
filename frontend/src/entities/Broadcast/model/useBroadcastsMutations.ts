import { notify } from '@/shared/lib/notify';
import { useAutoInvalidateMutation } from '@/shared/model';
import { broadcastKeys, broadcastsApi, type BroadcastCreate, type BroadcastResponse } from '../api';

/** Запускает срочную рассылку. */
export const useCreateBroadcast = () => {
  return useAutoInvalidateMutation<BroadcastResponse, unknown, BroadcastCreate>(
    data => broadcastsApi.create(data),
    [broadcastKeys.all],
    {
      onSuccess: data => {
        notify.success(`Рассылка отправлена: доставлено ${data.delivered} из ${data.targeted}`);
      },
    }
  );
};
