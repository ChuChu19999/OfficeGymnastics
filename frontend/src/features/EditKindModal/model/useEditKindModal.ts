import { useEffect, useMemo, useState } from 'react';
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
import { useUpdateKind, type Kind, type KindUpdate } from '@/entities/Kind';
import { extractErrorMessage } from '@/shared/lib/errors';
import { toDisplayString } from '@/shared/lib/formatting';
import { notify } from '@/shared/lib/notify';

export interface UseEditKindModalParams {
  open: boolean;
  kind: Kind | null;
  onClose: () => void;
  onSuccess?: () => void;
}

/** Оркестрация модалки редактирования вида и его исключений. */
export const useEditKindModal = ({ open, kind, onClose, onSuccess }: UseEditKindModalParams) => {
  const [form] = Form.useForm<KindUpdate>();
  const [exclusionForm] = Form.useForm<ExclusionCreate & ExclusionUpdate>();
  const updateKind = useUpdateKind();
  const createExclusion = useCreateExclusion();
  const updateExclusion = useUpdateExclusion();
  const deleteExclusion = useDeleteExclusion();
  const exclusionsQuery = useExclusions(open && Boolean(kind));
  const [createExclusionOpen, setCreateExclusionOpen] = useState(false);
  const [editExclusionOpen, setEditExclusionOpen] = useState(false);
  const [deleteExclusionOpen, setDeleteExclusionOpen] = useState(false);
  const [selectedExclusion, setSelectedExclusion] = useState<Exclusion | null>(null);

  const exclusions = useMemo(() => {
    if (!kind) {
      return [];
    }
    return (exclusionsQuery.data ?? []).filter(
      item => item.kind_id === kind.id || item.kind_id === null
    );
  }, [exclusionsQuery.data, kind]);

  useEffect(() => {
    if (open && kind) {
      form.setFieldsValue({
        name: kind.name,
        description: kind.description,
        is_active: kind.is_active,
      });
    }
  }, [open, kind, form]);

  useEffect(() => {
    if (createExclusionOpen && kind) {
      exclusionForm.resetFields();
      exclusionForm.setFieldsValue({ kind_id: kind.id, is_active: true });
    }
  }, [createExclusionOpen, kind, exclusionForm]);

  useEffect(() => {
    if (editExclusionOpen && selectedExclusion) {
      exclusionForm.setFieldsValue({
        kind_id: selectedExclusion.kind_id,
        username: selectedExclusion.username,
        hostname: selectedExclusion.hostname,
        reason: selectedExclusion.reason,
        is_active: selectedExclusion.is_active,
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
    if (!kind) {
      return;
    }
    try {
      const values = await form.validateFields();
      await updateKind.mutateAsync({
        id: kind.id,
        data: {
          name: values.name?.trim(),
          description: values.description?.trim() || null,
          is_active: values.is_active,
        },
      });
      onSuccess?.();
      onClose();
    } catch (error: unknown) {
      if (error && typeof error === 'object' && 'errorFields' in error) {
        return;
      }
      notify.error(extractErrorMessage(error, 'Не удалось обновить вид'));
    }
  };

  const handleCreateExclusion = async () => {
    try {
      const values = await exclusionForm.validateFields();
      await createExclusion.mutateAsync({
        kind_id: values.kind_id || kind?.id || null,
        username: values.username?.trim() || null,
        hostname: values.hostname?.trim() || null,
        reason: values.reason?.trim() || null,
        is_active: values.is_active ?? true,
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
          kind_id: values.kind_id || null,
          username: values.username?.trim() || null,
          hostname: values.hostname?.trim() || null,
          reason: values.reason?.trim() || null,
          is_active: values.is_active,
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
    'общее исключение';

  return {
    form,
    exclusionForm,
    loading: updateKind.isPending,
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
