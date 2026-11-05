import { CreatePayloadModal } from '@/features/CreatePayloadModal';
import { DeletePayloadModal } from '@/features/DeletePayloadModal';
import { EditPayloadModal } from '@/features/EditPayloadModal';
import { UploadPayloadImageModal } from '@/features/UploadPayloadImageModal';
import { useSchedules } from '@/entities/Schedule';
import { API_URL } from '@/shared/config';
import { KeycloakService } from '@/shared/lib/keycloak';
import { Button } from '@/shared/ui/Button';
import { ConfirmationModal } from '@/shared/ui/ConfirmationModal';
import { DeleteOutlined, EditOutlined, PlusOutlined, ThunderboltOutlined } from '@/shared/ui/icons';
import { LoadingCard } from '@/shared/ui/LoadingCard';
import { TableEmptyState } from '@/shared/ui/TableEmptyState';
import { usePayloadsPanel } from '../model/usePayloadsPanel';
import './PayloadsPanel.css';

const openPayloadPreview = (previewUrl: string) => {
  const url = new URL(`${API_URL}${previewUrl}`);
  const token = KeycloakService.getToken();
  if (token) {
    url.searchParams.set('access_token', token);
  }
  window.open(url.toString(), '_blank', 'noopener,noreferrer');
};

interface PayloadsPanelProps {
  kindId?: string;
  kindCode?: string;
  embedded?: boolean;
}

const formatSchedule = (
  mode: string,
  fixedTimes: string[],
  intervalMinutes: number | null
): string => {
  if (mode === 'interval') {
    return `каждые ${intervalMinutes ?? '—'} мин`;
  }
  return fixedTimes.join(', ') || 'без времён';
};

const PayloadsPanel = ({ kindId, kindCode, embedded = false }: PayloadsPanelProps) => {
  const panel = usePayloadsPanel({ kindId, kindCode });
  const items = panel.data ?? [];
  const { data: schedules = [], isLoading: schedulesLoading } = useSchedules();
  const scheduleByPayloadId = new Map(schedules.map(item => [item.payload_id, item]));
  const showLoader = (panel.isLoading || schedulesLoading) && items.length === 0;

  return (
    <div className={embedded ? 'payloads-panel-embedded' : 'payloads-page-container'}>
      <LoadingCard loading={showLoader} />

      <div className="payloads-page-header">
        <div className="payloads-page-header-left">
          <Button
            type="primary"
            icon={<PlusOutlined />}
            disabled={Boolean(kindId !== undefined && !kindId)}
            onClick={() => panel.setCreateOpen(true)}
          >
            Добавить уведомление
          </Button>
        </div>
      </div>

      {!panel.isLoading && items.length === 0 ? (
        <TableEmptyState
          title="Здесь будут уведомления"
          description="Добавьте первое уведомление."
          action={
            <Button
              type="primary"
              icon={<PlusOutlined />}
              disabled={Boolean(kindId !== undefined && !kindId)}
              onClick={() => panel.setCreateOpen(true)}
            >
              Добавить уведомление
            </Button>
          }
        />
      ) : null}

      {!panel.isLoading && items.length > 0 ? (
        <ul className="payloads-list">
          {items.map(item => {
            const schedule = scheduleByPayloadId.get(item.id);
            return (
              <li key={item.id} className="payloads-list-item">
                <div className="payloads-list-main">
                  <span className="payloads-list-name">{item.title}</span>
                  <span className="payloads-list-meta">
                    {item.body}
                    {schedule
                      ? ` · ${formatSchedule(schedule.mode, schedule.fixed_times, schedule.interval_minutes)}`
                      : ' · без расписания'}
                    {item.is_active ? '' : ' · выключено'}
                  </span>
                </div>
                <div className="payloads-list-actions">
                  <Button type="link" size="small" onClick={() => panel.openUpload(item.id)}>
                    Загрузить изображение
                  </Button>
                  <Button
                    type="link"
                    size="small"
                    onClick={() => openPayloadPreview(item.preview_url)}
                  >
                    Превью
                  </Button>
                  <Button
                    type="text"
                    size="small"
                    icon={<ThunderboltOutlined />}
                    className="payloads-broadcast-button"
                    title="Срочная рассылка"
                    onClick={() => panel.openBroadcast(item)}
                  />
                  <Button
                    type="text"
                    size="small"
                    icon={<EditOutlined />}
                    className="payloads-edit-button"
                    onClick={() => panel.openEdit(item)}
                  />
                  <Button
                    type="text"
                    size="small"
                    danger
                    icon={<DeleteOutlined />}
                    className="payloads-delete-button"
                    onClick={() => panel.openDelete(item)}
                  />
                </div>
              </li>
            );
          })}
        </ul>
      ) : null}

      {panel.createOpen ? (
        <CreatePayloadModal
          open={panel.createOpen}
          defaultKindId={kindId}
          onClose={() => panel.setCreateOpen(false)}
        />
      ) : null}

      {panel.uploadOpen ? (
        <UploadPayloadImageModal
          open={panel.uploadOpen}
          payloadId={panel.payloadId}
          onClose={panel.closeUpload}
        />
      ) : null}

      {panel.editOpen && panel.selected ? (
        <EditPayloadModal
          open={panel.editOpen}
          payload={panel.selected}
          onClose={panel.closeEdit}
        />
      ) : null}

      {panel.deleteOpen && panel.selected ? (
        <DeletePayloadModal
          open={panel.deleteOpen}
          payload={panel.selected}
          onClose={panel.closeDelete}
        />
      ) : null}

      {panel.broadcastOpen && panel.selected ? (
        <ConfirmationModal
          open={panel.broadcastOpen}
          title="Срочная рассылка"
          message={`Отправить уведомление «${panel.selected.title}» на все активные компьютеры прямо сейчас?`}
          confirmText="Подтвердить"
          cancelText="Отмена"
          modalWidth="450"
          onCancel={panel.closeBroadcast}
          onConfirm={() => {
            void panel.confirmBroadcast();
          }}
        />
      ) : null}
    </div>
  );
};

export default PayloadsPanel;
