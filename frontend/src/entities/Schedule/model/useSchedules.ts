import { useAutoRefetchQuery } from '@/shared/model';
import { scheduleKeys, schedulesApi, type Schedule, type ScheduleListFilters } from '../api';

/** Загружает список расписаний. */
export const useSchedules = (filters?: ScheduleListFilters, enabled = true) => {
  return useAutoRefetchQuery<Schedule[]>(
    scheduleKeys.list(filters),
    () => schedulesApi.list(filters),
    { enabled }
  );
};
