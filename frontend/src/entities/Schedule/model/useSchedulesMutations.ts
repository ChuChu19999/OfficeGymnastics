import { notify } from '@/shared/lib/notify';
import { useAutoInvalidateMutation } from '@/shared/model';
import {
  scheduleKeys,
  schedulesApi,
  type Schedule,
  type ScheduleCreate,
  type ScheduleUpdate,
} from '../api';

/** Создаёт расписание. */
export const useCreateSchedule = () => {
  return useAutoInvalidateMutation<Schedule, unknown, ScheduleCreate>(
    data => schedulesApi.create(data),
    [scheduleKeys.all],
    {
      onSuccess: () => {
        notify.success('Расписание добавлено');
      },
    }
  );
};

/** Обновляет расписание. */
export const useUpdateSchedule = () => {
  return useAutoInvalidateMutation<Schedule, unknown, { id: string; data: ScheduleUpdate }>(
    ({ id, data }) => schedulesApi.update(id, data),
    [scheduleKeys.all],
    {
      onSuccess: () => {
        notify.success('Расписание обновлено');
      },
    }
  );
};

/** Удаляет расписание. */
export const useDeleteSchedule = () => {
  return useAutoInvalidateMutation<void, unknown, string>(
    id => schedulesApi.delete(id),
    [scheduleKeys.all],
    {
      onSuccess: () => {
        notify.success('Расписание удалено');
      },
    }
  );
};
