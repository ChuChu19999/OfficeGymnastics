import { useEffect, useMemo, useState } from 'react';
import { useKinds, type Kind } from '@/entities/Kind';

/** Состояние экрана уведомлений: выбранный вид и CRUD видов. */
export const useNotificationsPage = () => {
  const kindsQuery = useKinds();
  const [selectedKindId, setSelectedKindId] = useState<string | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [editOpen, setEditOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [selectedKindForModal, setSelectedKindForModal] = useState<Kind | null>(null);

  const kinds = useMemo(() => kindsQuery.data ?? [], [kindsQuery.data]);
  const selectedKind = useMemo(
    () => kinds.find(kind => kind.id === selectedKindId) ?? null,
    [kinds, selectedKindId]
  );

  useEffect(() => {
    const firstKind = kinds[0];
    if (!firstKind) {
      setSelectedKindId(null);
      return;
    }
    if (!selectedKindId || !kinds.some(kind => kind.id === selectedKindId)) {
      setSelectedKindId(firstKind.id);
    }
  }, [kinds, selectedKindId]);

  const openEdit = (kind: Kind) => {
    setSelectedKindForModal(kind);
    setEditOpen(true);
  };

  const closeEdit = () => {
    setEditOpen(false);
    setSelectedKindForModal(null);
  };

  const openDelete = (kind: Kind) => {
    setSelectedKindForModal(kind);
    setDeleteOpen(true);
  };

  const closeDelete = () => {
    setDeleteOpen(false);
    setSelectedKindForModal(null);
  };

  return {
    ...kindsQuery,
    kinds,
    selectedKindId,
    setSelectedKindId,
    selectedKind,
    createOpen,
    setCreateOpen,
    editOpen,
    deleteOpen,
    selectedKindForModal,
    openEdit,
    closeEdit,
    openDelete,
    closeDelete,
  };
};
