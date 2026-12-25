import { useMemo, useState } from 'react';
import {
  useRegistrations,
  useUpdateRegistration,
  type Registration,
  type RegistrationListParams,
} from '@/entities/Registration';
import type { TablePaginationConfig, TableProps } from 'antd';
import type { FilterValue, SorterResult, TableCurrentDataSource } from 'antd/es/table/interface';

export type ActiveFilter = 'all' | 'active' | 'inactive';

const DEFAULT_PAGE_SIZE = 20;

const emptyToUndefined = (value: string): string | undefined => {
  const trimmed = value.trim();
  return trimmed ? trimmed : undefined;
};

export const useRegistrationsTable = () => {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(DEFAULT_PAGE_SIZE);
  const [sortBy, setSortBy] = useState('last_seen_at');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');

  const [employeeFullName, setEmployeeFullName] = useState('');
  const [username, setUsername] = useState('');
  const [employeeDepartment, setEmployeeDepartment] = useState('');
  const [employeeDivision, setEmployeeDivision] = useState('');
  const [hostname, setHostname] = useState('');
  const [callbackBaseUrl, setCallbackBaseUrl] = useState('');
  const [activeFilter, setActiveFilter] = useState<ActiveFilter>('all');

  const [applied, setApplied] = useState({
    employee_full_name: '',
    username: '',
    employee_department: '',
    employee_division: '',
    hostname: '',
    callback_base_url: '',
    activeFilter: 'all' as ActiveFilter,
  });

  const listParams = useMemo<RegistrationListParams>(() => {
    const isActive =
      applied.activeFilter === 'all' ? null : applied.activeFilter === 'active' ? true : false;
    return {
      page,
      page_size: pageSize,
      sort_by: sortBy,
      sort_order: sortOrder,
      employee_full_name: emptyToUndefined(applied.employee_full_name),
      username: emptyToUndefined(applied.username),
      employee_department: emptyToUndefined(applied.employee_department),
      employee_division: emptyToUndefined(applied.employee_division),
      hostname: emptyToUndefined(applied.hostname),
      callback_base_url: emptyToUndefined(applied.callback_base_url),
      is_active: isActive,
    };
  }, [page, pageSize, sortBy, sortOrder, applied]);

  const query = useRegistrations(listParams);
  const updateMutation = useUpdateRegistration();

  const applyFilters = () => {
    setPage(1);
    setApplied({
      employee_full_name: employeeFullName,
      username,
      employee_department: employeeDepartment,
      employee_division: employeeDivision,
      hostname,
      callback_base_url: callbackBaseUrl,
      activeFilter,
    });
  };

  const resetFilters = () => {
    setEmployeeFullName('');
    setUsername('');
    setEmployeeDepartment('');
    setEmployeeDivision('');
    setHostname('');
    setCallbackBaseUrl('');
    setActiveFilter('all');
    setPage(1);
    setApplied({
      employee_full_name: '',
      username: '',
      employee_department: '',
      employee_division: '',
      hostname: '',
      callback_base_url: '',
      activeFilter: 'all',
    });
  };

  const handleTableChange: TableProps<Registration>['onChange'] = (
    pagination: TablePaginationConfig,
    _filters: Record<string, FilterValue | null>,
    sorter: SorterResult<Registration> | SorterResult<Registration>[],
    extra: TableCurrentDataSource<Registration>
  ) => {
    const nextSize = pagination.pageSize ?? DEFAULT_PAGE_SIZE;
    setPageSize(nextSize);

    // При листании antd всё равно передаёт текущий sorter. Если сортировка ещё
    // не выбиралась в UI, у sorter нет order — ниже это ошибочно считалось
    // сбросом сортировки и возвращало страницу на 1.
    if (extra.action === 'paginate') {
      setPage(pagination.current ?? 1);
      return;
    }

    const single = Array.isArray(sorter) ? sorter[0] : sorter;
    const rawField = single?.columnKey ?? single?.field;
    const nextSortBy = Array.isArray(rawField)
      ? rawField.filter(part => typeof part === 'string').join('.')
      : typeof rawField === 'string' || typeof rawField === 'number'
        ? String(rawField)
        : '';

    if (nextSortBy && single?.order) {
      const nextSortOrder = single.order === 'ascend' ? 'asc' : 'desc';
      const sortChanged = nextSortBy !== sortBy || nextSortOrder !== sortOrder;
      setSortBy(nextSortBy);
      setSortOrder(nextSortOrder);
      setPage(sortChanged ? 1 : (pagination.current ?? 1));
      return;
    }

    // antd при отмене сортировки обнуляет order, columnKey и field.
    // Дефолт таблицы — last_seen_at desc: клик по этой колонке снимает order,
    // и без переключения направления список остаётся тем же.
    if (single && !single.order) {
      if (sortBy === 'last_seen_at' && (!nextSortBy || nextSortBy === 'last_seen_at')) {
        setSortOrder(current => (current === 'desc' ? 'asc' : 'desc'));
        setPage(1);
        return;
      }
      setSortBy('last_seen_at');
      setSortOrder('desc');
      setPage(1);
      return;
    }

    setPage(pagination.current ?? 1);
  };

  const toggleActive = (record: Registration, next: boolean) => {
    updateMutation.mutate({ id: record.id, data: { is_active: next } });
  };

  return {
    data: query.data?.items ?? [],
    total: query.data?.total ?? 0,
    page,
    pageSize,
    sortBy,
    sortOrder,
    // Фоновый refetch не должен гасить таблицу спиннером.
    isLoading: query.isLoading && query.data == null,
    employeeFullName,
    setEmployeeFullName,
    username,
    setUsername,
    employeeDepartment,
    setEmployeeDepartment,
    employeeDivision,
    setEmployeeDivision,
    hostname,
    setHostname,
    callbackBaseUrl,
    setCallbackBaseUrl,
    activeFilter,
    setActiveFilter,
    applyFilters,
    resetFilters,
    handleTableChange,
    toggleActive,
    isUpdating: updateMutation.isPending,
  };
};
