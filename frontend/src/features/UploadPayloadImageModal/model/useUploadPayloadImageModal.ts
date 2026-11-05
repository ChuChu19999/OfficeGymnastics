import { useEffect, useState } from 'react';
import { useUploadPayloadImage } from '@/entities/Payload';
import { extractErrorMessage } from '@/shared/lib/errors';
import { notify } from '@/shared/lib/notify';

export interface UseUploadPayloadImageModalParams {
  open: boolean;
  payloadId: string | null;
  onClose: () => void;
  onSuccess?: () => void;
}

/** Оркестрация модалки загрузки изображения. */
export const useUploadPayloadImageModal = ({
  open,
  payloadId,
  onClose,
  onSuccess,
}: UseUploadPayloadImageModalParams) => {
  const [file, setFile] = useState<File | null>(null);
  const uploadImage = useUploadPayloadImage();

  useEffect(() => {
    if (open) {
      setFile(null);
    }
  }, [open]);

  const handleSubmit = async () => {
    if (!payloadId) {
      return;
    }
    if (!file) {
      notify.error('Выберите файл изображения');
      return;
    }
    try {
      await uploadImage.mutateAsync({ id: payloadId, file });
      onSuccess?.();
      onClose();
    } catch (error: unknown) {
      notify.error(extractErrorMessage(error, 'Не удалось загрузить изображение'));
    }
  };

  return {
    file,
    setFile,
    loading: uploadImage.isPending,
    handleSubmit,
    handleClose: onClose,
  };
};
