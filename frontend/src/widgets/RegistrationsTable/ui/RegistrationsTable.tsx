import type { ReactNode } from 'react';
import { Switch, Table } from 'antd';
import dayjs from 'dayjs';
import type { Registration } from '@/entities/Registration';
import { Button } from '@/shared/ui/Button';
import { Input, Select } from '@/shared/ui/FormItems';
import { Tooltip } from '@/shared/ui/Tooltip';
import { useRegistrationsTable, type ActiveFilter } from '../model/useRegistrationsTable';
import type { ColumnsType, TablePaginationConfig } from 'antd/es/table';
import './RegistrationsTable.css';

const formatDateTime = (value: string): string => {
  const parsed = dayjs(value);
  return parsed.isValid() ? parsed.format('DD.MM.YYYY HH:mm:ss') : value;
};

const EllipsisCell = ({ text }: { text: string }): ReactNode => {
  const display = text.trim() ? text : '—';
  return (
    <Tooltip title={display} placement="top">
      <span className="registrations-table-cell-ellipsis">{display}</span>
    </Tooltip>
  );
};

const RegistrationsTable = () => {
  const table = useRegistrationsTable();

  const columns: ColumnsType<Registration> = [
    {
      title: 'ФИО пользователя',
      dataIndex: 'employee_full_name',
      key: 'employee_full_name',
      sorter: true,
      sortOrder:
        table.sortBy === 'employee_full_name'
          ? table.sortOrder === 'asc'
            ? 'ascend'
            : 'descend'
          : null,
      width: 220,
      ellipsis: { showTitle: false },
      render: (_value, record) => <EllipsisCell text={record.employee_full_name || ''} />,
    },
    {
      title: 'Username',
      dataIndex: 'username',
      key: 'username',
      sorter: true,
      sortOrder:
        table.sortBy === 'username' ? (table.sortOrder === 'asc' ? 'ascend' : 'descend') : null,
      width: 140,
      ellipsis: { showTitle: false },
      render: (_value, record) => <EllipsisCell text={record.username} />,
    },
    {
      title: 'Подразделение',
      dataIndex: 'employee_department',
      key: 'employee_department',
      sorter: true,
      sortOrder:
        table.sortBy === 'employee_department'
          ? table.sortOrder === 'asc'
            ? 'ascend'
            : 'descend'
          : null,
      width: 180,
      ellipsis: { showTitle: false },
      render: (_value, record) => <EllipsisCell text={record.employee_department || ''} />,
    },
    {
      title: 'Отдел',
      dataIndex: 'employee_division',
      key: 'employee_division',
      sorter: true,
      sortOrder:
        table.sortBy === 'employee_division'
          ? table.sortOrder === 'asc'
            ? 'ascend'
            : 'descend'
          : null,
      width: 160,
      ellipsis: { showTitle: false },
      render: (_value, record) => <EllipsisCell text={record.employee_division || ''} />,
    },
    {
      title: 'Hostname',
      dataIndex: 'hostname',
      key: 'hostname',
      sorter: true,
      sortOrder:
        table.sortBy === 'hostname' ? (table.sortOrder === 'asc' ? 'ascend' : 'descend') : null,
      width: 140,
      ellipsis: { showTitle: false },
      render: (_value, record) => <EllipsisCell text={record.hostname} />,
    },
    {
      title: 'IP callback',
      dataIndex: 'callback_base_url',
      key: 'callback_base_url',
      sorter: true,
      sortOrder:
        table.sortBy === 'callback_base_url'
          ? table.sortOrder === 'asc'
            ? 'ascend'
            : 'descend'
          : null,
      width: 200,
      ellipsis: { showTitle: false },
      render: (_value, record) => <EllipsisCell text={record.callback_base_url} />,
    },

    {
      title: 'Последняя активность',
      dataIndex: 'last_seen_at',
      key: 'last_seen_at',
      sorter: true,
      sortOrder:
        table.sortBy === 'last_seen_at' ? (table.sortOrder === 'asc' ? 'ascend' : 'descend') : null,
      width: 170,
      render: (_value, record) => formatDateTime(record.last_seen_at),
    },
    {
      title: 'ID',
      dataIndex: 'id',
      key: 'id',
      width: 280,
      ellipsis: { showTitle: false },
      render: (_value, record) => <EllipsisCell text={record.id} />,
    },

    {
      title: 'Дата регистрации',
      dataIndex: 'created_at',
      key: 'created_at',
      sorter: true,
      sortOrder:
        table.sortBy === 'created_at' ? (table.sortOrder === 'asc' ? 'ascend' : 'descend') : null,
      width: 170,
      render: (_value, record) => formatDateTime(record.created_at),
    },
    {
      title: 'Активен',
      dataIndex: 'is_active',
      key: 'is_active',
      sorter: true,
      sortOrder:
        table.sortBy === 'is_active' ? (table.sortOrder === 'asc' ? 'ascend' : 'descend') : null,
      width: 100,
      fixed: 'right',
      render: (value: boolean, record) => (
        <Switch
          checked={value}
          disabled={table.isUpdating}
          onChange={checked => table.toggleActive(record, checked)}
        />
      ),
    },
  ];

  const pagination: TablePaginationConfig = {
    current: table.page,
    pageSize: table.pageSize,
    total: table.total,
    showSizeChanger: true,
    pageSizeOptions: ['10', '20', '50', '100'],
    showTotal: total => `Всего: ${total}`,
  };

  return (
    <div className="registrations-table">
      <div className="registrations-table-filters">
        <Input
          allowClear
          placeholder="ФИО"
          value={table.employeeFullName}
          onChange={event => table.setEmployeeFullName(event.target.value)}
          onPressEnter={table.applyFilters}
        />
        <Input
          allowClear
          placeholder="Username"
          value={table.username}
          onChange={event => table.setUsername(event.target.value)}
          onPressEnter={table.applyFilters}
        />
        <Input
          allowClear
          placeholder="Подразделение"
          value={table.employeeDepartment}
          onChange={event => table.setEmployeeDepartment(event.target.value)}
          onPressEnter={table.applyFilters}
        />
        <Input
          allowClear
          placeholder="Отдел"
          value={table.employeeDivision}
          onChange={event => table.setEmployeeDivision(event.target.value)}
          onPressEnter={table.applyFilters}
        />
        <Input
          allowClear
          placeholder="Hostname"
          value={table.hostname}
          onChange={event => table.setHostname(event.target.value)}
          onPressEnter={table.applyFilters}
        />
        <Input
          allowClear
          placeholder="IP callback"
          value={table.callbackBaseUrl}
          onChange={event => table.setCallbackBaseUrl(event.target.value)}
          onPressEnter={table.applyFilters}
        />
        <Select
          value={table.activeFilter}
          onChange={value => table.setActiveFilter(value as ActiveFilter)}
          options={[
            { value: 'all', label: 'Все' },
            { value: 'active', label: 'Активные' },
            { value: 'inactive', label: 'Неактивные' },
          ]}
        />
        <div className="registrations-table-filters-actions">
          <Button type="primary" onClick={table.applyFilters}>
            Найти
          </Button>
          <Button onClick={table.resetFilters}>Сбросить</Button>
        </div>
      </div>

      <div className="registrations-table-body">
        <Table<Registration>
          rowKey="id"
          size="middle"
          loading={table.isLoading}
          columns={columns}
          dataSource={table.data}
          pagination={pagination}
          onChange={table.handleTableChange}
          sortDirections={['ascend', 'descend']}
          showSorterTooltip={false}
          scroll={{ x: 1800 }}
        />
      </div>
    </div>
  );
};

export default RegistrationsTable;
