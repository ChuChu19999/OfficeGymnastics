import { useMemo, useState } from 'react';
import { useCreateBroadcast } from '@/entities/Broadcast';
import { usePayloads, useUpdatePayload, type Payload } from '@/entities/Payload';
import { useSchedules, type Schedule } from '@/entities/Schedule';
import { extractErrorMessage } from '@/shared/lib/errors';
import { notify } from '@/shared/lib/notify';

export type PayloadActiveFilter = 'all' | 'active' | 'inactive';

const formatSchedule = (schedule: Schedule | undefined): string => {
  if (!schedule) {
    return 'без расписания';
  }
  if (schedule.mode === 'interval') {
    return `каждые ${schedule.interval_minutes ?? '—'} мин`;
  }
  return schedule.fixed_times.join(', ') || 'без времени показа';
};

const includesIgnoreCase = (value: string, needle: string): boolean => {
  if (!needle.trim()) {
    return true;
  }
  return value.toLocaleLowerCase().includes(needle.trim().toLocaleLowerCase());
};

/** Сравнение строк с учётом чисел: 2 < 10, а не «10» < «2». */
export const compareText = (left: string, right: string): number =>
  left.localeCompare(right, 'ru', { numeric: true, sensitivity: 'base' });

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

  const [title, setTitle] = useState('');
  const [body, setBody] = useState('');
  const [activeFilter, setActiveFilter] = useState<PayloadActiveFilter>('all');
  const [applied, setApplied] = useState({
    title: '',
    body: '',
    activeFilter: 'all' as PayloadActiveFilter,
  });

  const scheduleByPayloadId = useMemo(() => {
    const map = new Map<string, Schedule>();
    for (const item of schedulesQuery.data ?? []) {
      map.set(item.payload_id, item);
    }
    return map;
  }, [schedulesQuery.data]);

  const data = useMemo(() => {
    const items = payloadsQuery.data ?? [];
    return items.filter(item => {
      if (!includesIgnoreCase(item.title, applied.title)) {
        return false;
      }
      if (!includesIgnoreCase(item.body, applied.body)) {
        return false;
      }
      if (applied.activeFilter === 'active' && !item.is_active) {
        return false;
      }
      if (applied.activeFilter === 'inactive' && item.is_active) {
        return false;
      }
      return true;
    });
  }, [payloadsQuery.data, applied]);

  const applyFilters = () => {
    setApplied({
      title,
      body,
      activeFilter,
    });
  };

  const resetFilters = () => {
    setTitle('');
    setBody('');
    setActiveFilter('all');
    setApplied({
      title: '',
      body: '',
      activeFilter: 'all',
    });
  };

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
    isLoading: (payloadsQuery.isLoading || schedulesQuery.isLoading) && payloadsQuery.data == null,
    isUpdating: updatePayload.isPending,
    getScheduleSummary,
    title,
    setTitle,
    body,
    setBody,
    activeFilter,
    setActiveFilter,
    applyFilters,
    resetFilters,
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
