import type { ScheduleListFilters } from './schedules';

export const scheduleKeys = {
  all: ['schedules'] as const,
  lists: () => [...scheduleKeys.all, 'list'] as const,
  list: (filters?: ScheduleListFilters) => [...scheduleKeys.lists(), filters ?? null] as const,
};
