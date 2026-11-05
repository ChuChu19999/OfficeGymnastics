import { useDeleteKind, type Kind } from '@/entities/Kind';
import { extractErrorMessage } from '@/shared/lib/errors';
import { notify } from '@/shared/lib/notify';

export interface UseDeleteKindModalParams {
  kind: Kind | null;
  onClose: () => void;
  onSuccess?: () => void;
}

/** Оркестрация модалки удаления вида. */
export const useDeleteKindModal = ({ kind, onClose, onSuccess }: UseDeleteKindModalParams) => {
  const deleteKind = useDeleteKind();

  const handleConfirm = async () => {
    if (!kind) {
      return;
    }
    try {
      await deleteKind.mutateAsync(kind.id);
      onSuccess?.();
      onClose();
    } catch (error: unknown) {
      notify.error(extractErrorMessage(error, 'Не удалось удалить вид'));
    }
  };

  return {
    loading: deleteKind.isPending,
    handleConfirm,
    handleClose: onClose,
  };
};
