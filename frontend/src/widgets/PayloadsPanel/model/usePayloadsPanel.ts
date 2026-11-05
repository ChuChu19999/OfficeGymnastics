import { useMemo, useState } from 'react';
import { useCreateBroadcast } from '@/entities/Broadcast';
import { usePayloads, type Payload } from '@/entities/Payload';
import { extractErrorMessage } from '@/shared/lib/errors';
import { notify } from '@/shared/lib/notify';

export interface UsePayloadsPanelParams {
  kindId?: string;
  kindCode?: string;
}

/** Состояние панели уведомлений выбранного вида. */
export const usePayloadsPanel = ({ kindId, kindCode }: UsePayloadsPanelParams = {}) => {
  // Все уведомления сразу — при смене вида только фильтр, без повторного запроса.
  const query = usePayloads();
  const createBroadcast = useCreateBroadcast();
  const data = useMemo(() => {
    const items = query.data ?? [];
    if (!kindId) {
      return items;
    }
    return items.filter(item => item.kind_id === kindId);
  }, [kindId, query.data]);

  const [createOpen, setCreateOpen] = useState(false);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [editOpen, setEditOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [broadcastOpen, setBroadcastOpen] = useState(false);
  const [payloadId, setPayloadId] = useState<string | null>(null);
  const [selected, setSelected] = useState<Payload | null>(null);

  const openUpload = (id: string) => {
    setPayloadId(id);
    setUploadOpen(true);
  };

  const closeUpload = () => {
    setUploadOpen(false);
    setPayloadId(null);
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
    if (!kindCode) {
      notify.error('Не выбран вид уведомления');
      return;
    }
    setSelected(payload);
    setBroadcastOpen(true);
  };

  const closeBroadcast = () => {
    setBroadcastOpen(false);
    setSelected(null);
  };

  const confirmBroadcast = async () => {
    if (!kindCode || !selected) {
      return;
    }
    try {
      await createBroadcast.mutateAsync({
        kind_code: kindCode,
        payload_id: selected.id,
        priority: 'urgent',
      });
      setBroadcastOpen(false);
      setSelected(null);
    } catch (error: unknown) {
      notify.error(extractErrorMessage(error, 'Не удалось выполнить срочную рассылку'));
    }
  };

  return {
    ...query,
    data,
    createOpen,
    setCreateOpen,
    uploadOpen,
    payloadId,
    openUpload,
    closeUpload,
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
    broadcastLoading: createBroadcast.isPending,
  };
};
