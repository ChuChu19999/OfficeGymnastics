import { useDeletePayload, type Payload } from '@/entities/Payload';
import { extractErrorMessage } from '@/shared/lib/errors';
import { notify } from '@/shared/lib/notify';

export interface UseDeletePayloadModalParams {
  payload: Payload | null;
  onClose: () => void;
  onSuccess?: () => void;
}

/** Оркестрация модалки удаления уведомления. */
export const useDeletePayloadModal = ({
  payload,
  onClose,
  onSuccess,
}: UseDeletePayloadModalParams) => {
  const deletePayload = useDeletePayload();

  const handleConfirm = async () => {
    if (!payload) {
      return;
    }
    try {
      await deletePayload.mutateAsync(payload.id);
      onSuccess?.();
      onClose();
    } catch (error: unknown) {
      notify.error(extractErrorMessage(error, 'Не удалось удалить уведомление'));
    }
  };

  return {
    loading: deletePayload.isPending,
    handleConfirm,
    handleClose: onClose,
  };
};
