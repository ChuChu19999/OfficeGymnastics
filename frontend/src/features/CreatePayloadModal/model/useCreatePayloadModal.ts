import { useEffect } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { Form } from 'antd';
import { payloadKeys, payloadsApi, type PayloadCreate } from '@/entities/Payload';
import {
  buildScheduleFields,
  hasScheduleMode,
  scheduleKeys,
  schedulesApi,
  type ScheduleFormValues,
} from '@/entities/Schedule';
import { extractErrorMessage } from '@/shared/lib/errors';
import { notify } from '@/shared/lib/notify';

type CreatePayloadFormValues = PayloadCreate & ScheduleFormValues;

export interface UseCreatePayloadModalParams {
  open: boolean;
  onClose: () => void;
  onSuccess?: () => void;
  defaultKindId?: string;
}

/** Оркестрация модалки добавления уведомления (с опциональным расписанием). */
export const useCreatePayloadModal = ({
  open,
  onClose,
  onSuccess,
  defaultKindId,
}: UseCreatePayloadModalParams) => {
  const [form] = Form.useForm<CreatePayloadFormValues>();
  const queryClient = useQueryClient();

  useEffect(() => {
    if (open) {
      form.resetFields();
      form.setFieldsValue({
        kind_id: defaultKindId,
        is_active: true,
        mode: null,
        workdays_only: true,
      });
    }
  }, [open, form, defaultKindId]);

  const handleSubmit = async () => {
    try {
      const values = await form.validateFields();
      const payload = await payloadsApi.create({
        kind_id: values.kind_id,
        title: values.title.trim(),
        body: values.body.trim(),
        is_active: values.is_active ?? true,
      });
      if (hasScheduleMode(values.mode)) {
        await schedulesApi.create({
          payload_id: payload.id,
          ...buildScheduleFields(values),
        });
      }
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: payloadKeys.all }),
        queryClient.invalidateQueries({ queryKey: scheduleKeys.all }),
      ]);
      notify.success('Уведомление добавлено');
      onSuccess?.();
      onClose();
    } catch (error: unknown) {
      if (error && typeof error === 'object' && 'errorFields' in error) {
        return;
      }
      notify.error(extractErrorMessage(error, 'Не удалось добавить уведомление'));
    }
  };

  return {
    form,
    handleSubmit,
    handleClose: onClose,
  };
};
