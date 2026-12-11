import type { ReactNode } from 'react';
import { Switch, Table } from 'antd';
import { CreatePayloadModal } from '@/features/CreatePayloadModal';
import { DeletePayloadModal } from '@/features/DeletePayloadModal';
import { EditPayloadModal } from '@/features/EditPayloadModal';
import type { Payload } from '@/entities/Payload';
import { resolveApiUrl } from '@/shared/config';
import { Button } from '@/shared/ui/Button';
import { ConfirmationModal } from '@/shared/ui/ConfirmationModal';
import { Input, Select } from '@/shared/ui/FormItems';
import {
  DeleteOutlined,
  EditOutlined,
  EyeOutlined,
  PlusOutlined,
  ThunderboltOutlined,
} from '@/shared/ui/icons';
import { Tooltip } from '@/shared/ui/Tooltip';
import { compareText, usePayloadsTable, type PayloadActiveFilter } from '../model/usePayloadsTable';
import type { ColumnsType } from 'antd/es/table';
import './PayloadsTable.css';

const openPayloadPreview = (previewUrl: string) => {
  window.open(resolveApiUrl(previewUrl), '_blank', 'noopener,noreferrer');
};

const EllipsisCell = ({ text }: { text: string }): ReactNode => {
  const display = text.trim() ? text : '—';
  return (
    <Tooltip title={display} placement="top">
      <span className="payloads-table-cell-ellipsis">{display}</span>
    </Tooltip>
  );
};

const PayloadsTable = () => {
  const table = usePayloadsTable();

  const columns: ColumnsType<Payload> = [
    {
      title: 'Заголовок',
      dataIndex: 'title',
      key: 'title',
      width: 200,
      sorter: (a, b) => compareText(a.title, b.title),
      ellipsis: { showTitle: false },
      render: (_value, record) => <EllipsisCell text={record.title} />,
    },
    {
      title: 'Текст',
      dataIndex: 'body',
      key: 'body',
      sorter: (a, b) => compareText(a.body, b.body),
      ellipsis: { showTitle: false },
      render: (_value, record) => <EllipsisCell text={record.body} />,
    },
    {
      title: 'Расписание',
      key: 'schedule',
      width: 180,
      sorter: (a, b) => compareText(table.getScheduleSummary(a.id), table.getScheduleSummary(b.id)),
      ellipsis: { showTitle: false },
      render: (_value, record) => <EllipsisCell text={table.getScheduleSummary(record.id)} />,
    },
    {
      title: 'Активно',
      dataIndex: 'is_active',
      key: 'is_active',
      width: 100,
      sorter: (a, b) => Number(a.is_active) - Number(b.is_active),
      render: (value: boolean, record) => (
        <Switch
          checked={value}
          disabled={table.isUpdating}
          onChange={checked => {
            void table.toggleActive(record, checked);
          }}
        />
      ),
    },
    {
      title: 'Действия',
      key: 'actions',
      width: 520,
      fixed: 'right',
      render: (_value, record) => (
        <div className="payloads-table-actions">
          <Button
            unwrapped
            type="link"
            size="small"
            icon={<EyeOutlined />}
            className="payloads-table-preview"
            onClick={() => openPayloadPreview(record.preview_url)}
          >
            Предпросмотр
          </Button>
          <Button
            unwrapped
            type="link"
            size="small"
            icon={<ThunderboltOutlined />}
            className="payloads-table-broadcast"
            onClick={() => table.openBroadcast(record)}
          >
            Срочная рассылка
          </Button>
          <Button
            unwrapped
            type="link"
            size="small"
            icon={<EditOutlined />}
            className="payloads-table-edit"
            onClick={() => table.openEdit(record)}
          >
            Редактировать
          </Button>
          <Button
            unwrapped
            type="link"
            size="small"
            danger
            icon={<DeleteOutlined />}
            onClick={() => table.openDelete(record)}
          >
            Удалить
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className="payloads-table-root">
      <div className="payloads-table-toolbar">
        <Button type="primary" icon={<PlusOutlined />} onClick={() => table.setCreateOpen(true)}>
          Добавить уведомление
        </Button>
      </div>

      <div className="payloads-table">
        <div className="payloads-table-filters">
          <Input
            allowClear
            placeholder="Заголовок"
            value={table.title}
            onChange={event => table.setTitle(event.target.value)}
            onPressEnter={table.applyFilters}
          />
          <Input
            allowClear
            placeholder="Текст"
            value={table.body}
            onChange={event => table.setBody(event.target.value)}
            onPressEnter={table.applyFilters}
          />
          <Select
            value={table.activeFilter}
            onChange={value => table.setActiveFilter(value as PayloadActiveFilter)}
            options={[
              { value: 'all', label: 'Все' },
              { value: 'active', label: 'Активные' },
              { value: 'inactive', label: 'Неактивные' },
            ]}
          />
          <div className="payloads-table-filters-actions">
            <Button type="primary" onClick={table.applyFilters}>
              Найти
            </Button>
            <Button onClick={table.resetFilters}>Сбросить</Button>
          </div>
        </div>

        <div className="payloads-table-body">
          <Table<Payload>
            rowKey="id"
            size="middle"
            loading={table.isLoading}
            columns={columns}
            dataSource={table.data}
            pagination={{
              showSizeChanger: true,
              pageSizeOptions: ['10', '20', '50'],
              showTotal: total => `Всего: ${total}`,
            }}
            sortDirections={['ascend', 'descend']}
            showSorterTooltip={false}
            locale={{ emptyText: 'Уведомления не найдены' }}
            scroll={{ x: 1200 }}
          />
        </div>
      </div>

      {table.createOpen ? (
        <CreatePayloadModal open={table.createOpen} onClose={() => table.setCreateOpen(false)} />
      ) : null}

      {table.editOpen && table.selected ? (
        <EditPayloadModal
          open={table.editOpen}
          payload={table.selected}
          onClose={table.closeEdit}
        />
      ) : null}

      {table.deleteOpen && table.selected ? (
        <DeletePayloadModal
          open={table.deleteOpen}
          payload={table.selected}
          onClose={table.closeDelete}
        />
      ) : null}

      {table.broadcastOpen && table.selected ? (
        <ConfirmationModal
          open={table.broadcastOpen}
          title="Срочная рассылка"
          message={`Отправить уведомление «${table.selected.title}» на все активные компьютеры прямо сейчас?`}
          confirmText="Подтвердить"
          cancelText="Отмена"
          modalWidth="450"
          onCancel={table.closeBroadcast}
          onConfirm={() => {
            void table.confirmBroadcast();
          }}
        />
      ) : null}
    </div>
  );
};

export default PayloadsTable;
