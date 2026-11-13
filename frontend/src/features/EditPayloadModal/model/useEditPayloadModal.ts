import { useEffect, useMemo, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { Form } from 'antd';
import {
  buildPayloadImageUrl,
  payloadKeys,
  payloadsApi,
  type Payload,
  type PayloadUpdate,
} from '@/entities/Payload';
import {
  buildScheduleFields,
  hasScheduleMode,
  scheduleKeys,
  schedulesApi,
  useSchedules,
  type ScheduleFormValues,
} from '@/entities/Schedule';
import { extractErrorMessage } from '@/shared/lib/errors';
import { notify } from '@/shared/lib/notify';

type EditPayloadFormValues = PayloadUpdate & ScheduleFormValues;

export interface UseEditPayloadModalParams {
  open: boolean;
  payload: Payload | null;
  onClose: () => void;
  onSuccess?: () => void;
}

/** Оркестрация модалки редактирования уведомления (с опциональным расписанием и изображением). */
export const useEditPayloadModal = ({
  open,
  payload,
  onClose,
  onSuccess,
}: UseEditPayloadModalParams) => {
  const [form] = Form.useForm<EditPayloadFormValues>();
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [keepExistingImage, setKeepExistingImage] = useState(false);
  const queryClient = useQueryClient();
  const schedulesQuery = useSchedules(
    payload ? { payload_id: payload.id } : undefined,
    open && Boolean(payload)
  );
  const schedule = schedulesQuery.data?.[0] ?? null;
  const existingImageUrl = useMemo(() => {
    if (!payload?.has_file) {
      return null;
    }
    return buildPayloadImageUrl(payload.id, payload.file_checksum);
  }, [payload]);

  useEffect(() => {
    if (!open || !payload || schedulesQuery.isLoading) {
      return;
    }
    form.setFieldsValue({
      title: payload.title,
      body: payload.body,
      is_active: payload.is_active,
      mode: schedule?.mode ?? null,
      fixed_times_text: schedule?.fixed_times.join(', ') ?? '',
      interval_minutes: schedule?.interval_minutes ?? null,
      workdays_only: schedule?.workdays_only ?? true,
      work_start: schedule?.work_start ?? null,
      work_end: schedule?.work_end ?? null,
    });
    setImageFile(null);
    setKeepExistingImage(Boolean(payload.has_file));
  }, [open, payload, schedule, schedulesQuery.isLoading, form]);

  const handleSubmit = async () => {
    if (!payload) {
      return;
    }
    try {
      const values = await form.validateFields();
      await payloadsApi.update(payload.id, {
        title: values.title?.trim(),
        body: values.body?.trim(),
        is_active: values.is_active,
      });
      if (imageFile) {
        await payloadsApi.uploadImage(payload.id, imageFile);
      } else if (payload.has_file && !keepExistingImage) {
        await payloadsApi.deleteImage(payload.id);
      }
      if (hasScheduleMode(values.mode)) {
        const scheduleFields = buildScheduleFields(values);
        if (schedule) {
          await schedulesApi.update(schedule.id, scheduleFields);
        } else {
          await schedulesApi.create({
            payload_id: payload.id,
            ...scheduleFields,
          });
        }
      } else if (schedule) {
        await schedulesApi.delete(schedule.id);
      }
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: payloadKeys.all }),
        queryClient.invalidateQueries({ queryKey: scheduleKeys.all }),
      ]);
      notify.success('Уведомление сохранено');
      onSuccess?.();
      onClose();
    } catch (error: unknown) {
      if (error && typeof error === 'object' && 'errorFields' in error) {
        return;
      }
      notify.error(extractErrorMessage(error, 'Не удалось сохранить уведомление'));
    }
  };

  return {
    form,
    imageFile,
    setImageFile,
    keepExistingImage,
    existingImageUrl,
    existingContentType: payload?.file_content_type ?? null,
    detachExistingImage: () => {
      setKeepExistingImage(false);
      setImageFile(null);
    },
    schedulesLoading: schedulesQuery.isLoading,
    handleSubmit,
    handleClose: onClose,
  };
};
