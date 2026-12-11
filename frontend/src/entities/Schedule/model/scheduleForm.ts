import type { ScheduleMode } from '../api';

export type ScheduleModeFormValue = ScheduleMode | null | undefined;

export interface ScheduleFormValues {
  mode?: ScheduleModeFormValue;
  fixed_times_text?: string;
  interval_minutes?: number | null;
  workdays_only?: boolean;
  work_start?: string | null;
  work_end?: string | null;
}

/** Есть ли в форме выбранный режим расписания. */
export const hasScheduleMode = (mode: ScheduleModeFormValue): mode is ScheduleMode =>
  mode === 'fixed_times' || mode === 'interval';

/** Разобрать время показа из строки «10:00, 12:30». */
export const parseFixedTimes = (value: string | undefined): string[] =>
  (value ?? '')
    .split(/[,;\n]+/)
    .map(item => item.trim())
    .filter(Boolean);

/** Собрать поля расписания из формы (без payload_id). */
export const buildScheduleFields = (values: ScheduleFormValues) => {
  if (!hasScheduleMode(values.mode)) {
    throw new Error('Режим расписания не выбран');
  }
  const fixedTimes = values.mode === 'fixed_times' ? parseFixedTimes(values.fixed_times_text) : [];
  return {
    mode: values.mode,
    fixed_times: fixedTimes,
    interval_minutes: values.mode === 'interval' ? (values.interval_minutes ?? null) : null,
    workdays_only: values.workdays_only ?? true,
    work_start: values.work_start || null,
    work_end: values.work_end || null,
    is_active: true,
  };
};
