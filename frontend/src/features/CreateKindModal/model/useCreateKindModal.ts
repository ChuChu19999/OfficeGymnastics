import { useEffect } from 'react';
import { Form } from 'antd';
import { useCreateKind, type KindCreate } from '@/entities/Kind';
import { extractErrorMessage } from '@/shared/lib/errors';
import { notify } from '@/shared/lib/notify';

export interface UseCreateKindModalParams {
  open: boolean;
  onClose: () => void;
  onSuccess?: () => void;
}

/** Оркестрация модалки добавления вида. */
export const useCreateKindModal = ({ open, onClose, onSuccess }: UseCreateKindModalParams) => {
  const [form] = Form.useForm<KindCreate>();
  const createKind = useCreateKind();

  useEffect(() => {
    if (open) {
      form.resetFields();
    }
  }, [open, form]);

  const handleSubmit = async () => {
    try {
      const values = await form.validateFields();
      await createKind.mutateAsync({
        code: values.code.trim(),
        name: values.name.trim(),
        description: values.description?.trim() || null,
        is_active: values.is_active ?? true,
      });
      onSuccess?.();
      onClose();
    } catch (error: unknown) {
      if (error && typeof error === 'object' && 'errorFields' in error) {
        return;
      }
      notify.error(extractErrorMessage(error, 'Не удалось добавить вид'));
    }
  };

  return {
    form,
    loading: createKind.isPending,
    handleSubmit,
    handleClose: onClose,
  };
};
