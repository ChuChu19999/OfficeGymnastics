import type { Kind } from '@/entities/Kind';
import { ConfirmationModal } from '@/shared/ui/ConfirmationModal';
import { useDeleteKindModal } from '../model/useDeleteKindModal';

interface DeleteKindModalProps {
  open: boolean;
  kind: Kind | null;
  onClose: () => void;
  onSuccess?: () => void;
}

const DeleteKindModal = ({ open, kind, onClose, onSuccess }: DeleteKindModalProps) => {
  const modal = useDeleteKindModal({ kind, onClose, onSuccess });

  if (!open || !kind) {
    return null;
  }

  return (
    <ConfirmationModal
      open={open}
      title="Удаление вида"
      message={`Удалить вид «${kind.name}»? Действие необратимо.`}
      confirmText="Подтвердить"
      cancelText="Отмена"
      onConfirm={() => {
        void modal.handleConfirm();
      }}
      onCancel={modal.handleClose}
      modalWidth="450"
    />
  );
};

export default DeleteKindModal;
