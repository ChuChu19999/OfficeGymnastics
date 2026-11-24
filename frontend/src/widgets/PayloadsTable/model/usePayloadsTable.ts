import { useMemo, useState } from 'react';
import { useCreateBroadcast } from '@/entities/Broadcast';
import { usePayloads, useUpdatePayload, type Payload } from '@/entities/Payload';
import { useSchedules, type Schedule } from '@/entities/Schedule';
import { extractErrorMessage } from '@/shared/lib/errors';
import { notify } from '@/shared/lib/notify';

const formatSchedule = (schedule: Schedule | undefined): string => {
  if (!schedule) {
    return 'без расписания';
  }
  if (schedule.mode === 'interval') {
    return `каждые ${schedule.interval_minutes ?? '—'} мин`;
  }
  return schedule.fixed_times.join(', ') || 'без времён';
};

/** Состояние таблицы уведомлений: CRUD, предпросмотр и срочная рассылка. */
export const usePayloadsTable = () => {
  const payloadsQuery = usePayloads();
  const schedulesQuery = useSchedules();
  const updatePayload = useUpdatePayload();
  const createBroadcast = useCreateBroadcast();

  const [createOpen, setCreateOpen] = useState(false);
  const [editOpen, setEditOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [broadcastOpen, setBroadcastOpen] = useState(false);
  const [selected, setSelected] = useState<Payload | null>(null);

  const scheduleByPayloadId = useMemo(() => {
    const map = new Map<string, Schedule>();
    for (const item of schedulesQuery.data ?? []) {
      map.set(item.payload_id, item);
    }
    return map;
  }, [schedulesQuery.data]);

  const data = useMemo(() => payloadsQuery.data ?? [], [payloadsQuery.data]);

  const getScheduleSummary = (payloadId: string): string => {
    return formatSchedule(scheduleByPayloadId.get(payloadId));
  };

  const openEdit = (payload: Payload) => {
    setSelected(payload);
    setEditOpen(true);
  };

  const closeEdit = () => {
    setEditOpen(false);
    setSelected(null);
  };

  const openDelete = (payload: Payload) => {
    setSelected(payload);
    setDeleteOpen(true);
  };

  const closeDelete = () => {
    setDeleteOpen(false);
    setSelected(null);
  };

  const openBroadcast = (payload: Payload) => {
    setSelected(payload);
    setBroadcastOpen(true);
  };

  const closeBroadcast = () => {
    setBroadcastOpen(false);
    setSelected(null);
  };

  const confirmBroadcast = async () => {
    if (!selected) {
      return;
    }
    try {
      await createBroadcast.mutateAsync({
        payload_id: selected.id,
        priority: 'urgent',
      });
      setBroadcastOpen(false);
      setSelected(null);
    } catch (error: unknown) {
      notify.error(extractErrorMessage(error, 'Не удалось выполнить срочную рассылку'));
    }
  };

  const toggleActive = async (payload: Payload, checked: boolean) => {
    try {
      await updatePayload.mutateAsync({
        id: payload.id,
        data: { is_active: checked },
      });
    } catch (error: unknown) {
      notify.error(extractErrorMessage(error, 'Не удалось изменить активность'));
    }
  };

  return {
    data,
    isLoading: payloadsQuery.isLoading || schedulesQuery.isLoading,
    isUpdating: updatePayload.isPending,
    getScheduleSummary,
    createOpen,
    setCreateOpen,
    editOpen,
    deleteOpen,
    broadcastOpen,
    selected,
    openEdit,
    closeEdit,
    openDelete,
    closeDelete,
    openBroadcast,
    closeBroadcast,
    confirmBroadcast,
    toggleActive,
    broadcastLoading: createBroadcast.isPending,
  };
};
