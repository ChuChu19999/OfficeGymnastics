import { useEffect, useMemo, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { Form } from 'antd';
import {
  useCreateExclusion,
  useDeleteExclusion,
  useExclusions,
  useUpdateExclusion,
  type Exclusion,
  type ExclusionCreate,
  type ExclusionUpdate,
} from '@/entities/Exclusion';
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
import { toDisplayString } from '@/shared/lib/formatting';
import { notify } from '@/shared/lib/notify';

type EditPayloadFormValues = PayloadUpdate &
  ScheduleFormValues & {
    exclusion_mode?: Payload['exclusion_mode'];
  };

export interface UseEditPayloadModalParams {
  open: boolean;
  payload: Payload | null;
  onClose: () => void;
  onSuccess?: () => void;
}

/** Оркестрация модалки редактирования уведомления, расписания, изображения и исключений. */
export const useEditPayloadModal = ({
  open,
  payload,
  onClose,
  onSuccess,
}: UseEditPayloadModalParams) => {
  const [form] = Form.useForm<EditPayloadFormValues>();
  const [exclusionForm] = Form.useForm<ExclusionCreate & ExclusionUpdate>();
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [keepExistingImage, setKeepExistingImage] = useState(false);
  const [createExclusionOpen, setCreateExclusionOpen] = useState(false);
  const [editExclusionOpen, setEditExclusionOpen] = useState(false);
  const [deleteExclusionOpen, setDeleteExclusionOpen] = useState(false);
  const [selectedExclusion, setSelectedExclusion] = useState<Exclusion | null>(null);
  const queryClient = useQueryClient();
  const createExclusion = useCreateExclusion();
  const updateExclusion = useUpdateExclusion();
  const deleteExclusion = useDeleteExclusion();
  const schedulesQuery = useSchedules(
    payload ? { payload_id: payload.id } : undefined,
    open && Boolean(payload)
  );
  const exclusionsQuery = useExclusions(
    payload ? { payload_id: payload.id } : undefined,
    open && Boolean(payload)
  );
  const schedule = schedulesQuery.data?.[0] ?? null;
  const exclusions = useMemo(() => {
    if (!payload) {
      return [];
    }
    return (exclusionsQuery.data ?? []).filter(
      item => item.payload_id === payload.id || item.payload_id === null
    );
  }, [exclusionsQuery.data, payload]);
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
      exclusion_mode: payload.exclusion_mode ?? 'exclude',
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

  useEffect(() => {
    if (createExclusionOpen && payload) {
      exclusionForm.resetFields();
      exclusionForm.setFieldsValue({ payload_id: payload.id });
    }
  }, [createExclusionOpen, payload, exclusionForm]);

  useEffect(() => {
    if (editExclusionOpen && selectedExclusion) {
      exclusionForm.setFieldsValue({
        payload_id: selectedExclusion.payload_id,
        username: selectedExclusion.username,
        hostname: selectedExclusion.hostname,
        reason: selectedExclusion.reason,
      });
    }
  }, [editExclusionOpen, selectedExclusion, exclusionForm]);

  const openEditExclusion = (exclusion: Exclusion) => {
    setSelectedExclusion(exclusion);
    setEditExclusionOpen(true);
  };

  const closeEditExclusion = () => {
    setEditExclusionOpen(false);
    setSelectedExclusion(null);
  };

  const openDeleteExclusion = (exclusion: Exclusion) => {
    setSelectedExclusion(exclusion);
    setDeleteExclusionOpen(true);
  };

  const closeDeleteExclusion = () => {
    setDeleteExclusionOpen(false);
    setSelectedExclusion(null);
  };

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
        exclusion_mode: values.exclusion_mode,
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

  const handleCreateExclusion = async () => {
    try {
      const values = await exclusionForm.validateFields();
      await createExclusion.mutateAsync({
        payload_id: values.payload_id || payload?.id || null,
        username: values.username?.trim() || null,
        hostname: values.hostname?.trim() || null,
        reason: values.reason?.trim() || null,
      });
      setCreateExclusionOpen(false);
    } catch (error: unknown) {
      if (error && typeof error === 'object' && 'errorFields' in error) {
        return;
      }
      notify.error(extractErrorMessage(error, 'Не удалось добавить исключение'));
    }
  };

  const handleUpdateExclusion = async () => {
    if (!selectedExclusion) {
      return;
    }
    try {
      const values = await exclusionForm.validateFields();
      await updateExclusion.mutateAsync({
        id: selectedExclusion.id,
        data: {
          payload_id: values.payload_id || payload?.id || null,
          username: values.username?.trim() || null,
          hostname: values.hostname?.trim() || null,
          reason: values.reason?.trim() || null,
        },
      });
      closeEditExclusion();
    } catch (error: unknown) {
      if (error && typeof error === 'object' && 'errorFields' in error) {
        return;
      }
      notify.error(extractErrorMessage(error, 'Не удалось обновить исключение'));
    }
  };

  const handleDeleteExclusion = async () => {
    if (!selectedExclusion) {
      return;
    }
    try {
      await deleteExclusion.mutateAsync(selectedExclusion.id);
      closeDeleteExclusion();
    } catch (error: unknown) {
      notify.error(extractErrorMessage(error, 'Не удалось удалить исключение'));
    }
  };

  const deleteExclusionLabel =
    toDisplayString(selectedExclusion?.username) ||
    toDisplayString(selectedExclusion?.hostname) ||
    'исключение';

  return {
    form,
    exclusionForm,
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
    exclusions,
    createExclusionOpen,
    setCreateExclusionOpen,
    editExclusionOpen,
    deleteExclusionOpen,
    selectedExclusion,
    deleteExclusionLabel,
    openEditExclusion,
    closeEditExclusion,
    openDeleteExclusion,
    closeDeleteExclusion,
    handleSubmit,
    handleCreateExclusion,
    handleUpdateExclusion,
    handleDeleteExclusion,
    handleClose: onClose,
  };
};
