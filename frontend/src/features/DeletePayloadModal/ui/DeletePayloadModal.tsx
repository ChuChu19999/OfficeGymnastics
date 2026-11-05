import type { Payload } from '@/entities/Payload';
import { ConfirmationModal } from '@/shared/ui/ConfirmationModal';
import { useDeletePayloadModal } from '../model/useDeletePayloadModal';

interface DeletePayloadModalProps {
  open: boolean;
  payload: Payload | null;
  onClose: () => void;
  onSuccess?: () => void;
}

const DeletePayloadModal = ({ open, payload, onClose, onSuccess }: DeletePayloadModalProps) => {
  const modal = useDeletePayloadModal({ payload, onClose, onSuccess });

  if (!open || !payload) {
    return null;
  }

  return (
    <ConfirmationModal
      open={open}
      title="Удаление уведомления"
      message={`Удалить уведомление «${payload.title}»? Действие необратимо.`}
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

export default DeletePayloadModal;
