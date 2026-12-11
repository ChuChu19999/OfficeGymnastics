import { Form, InputNumber, Switch } from 'antd';
import { Input, Select } from '@/shared/ui/FormItems';
import type { ScheduleModeFormValue } from '../model/scheduleForm';

/** Поля расписания внутри формы уведомления. */
export const ScheduleFormFields = () => {
  const mode = Form.useWatch<ScheduleModeFormValue>('mode');

  return (
    <>
      <Form.Item
        name="mode"
        label="Режим расписания"
        tooltip="Пусто — по расписанию не отправляется"
      >
        <Select
          allowClear
          placeholder="Без расписания"

          options={[
            { value: 'fixed_times', label: 'Фиксированное время' },
            { value: 'interval', label: 'Интервал' },
          ]}
        />
      </Form.Item>
      {mode === 'fixed_times' ? (
        <Form.Item
          name="fixed_times_text"
          label="Время показа (через запятую)"
          rules={[{ required: true, message: 'Укажите хотя бы одно время' }]}
        >
          <Input placeholder="10:00, 12:30, 15:00" />
        </Form.Item>
      ) : null}
      {mode === 'interval' ? (
        <Form.Item
          name="interval_minutes"
          label="Интервал, мин"
          rules={[{ required: true, message: 'Укажите интервал' }]}
        >
          <InputNumber min={1} style={{ width: '100%' }} />
        </Form.Item>
      ) : null}
      {mode ? (
        <>
          <Form.Item name="work_start" label="Начало работы">
            <Input placeholder="09:00:00" />
          </Form.Item>
          <Form.Item name="work_end" label="Конец работы">
            <Input placeholder="18:00:00" />
          </Form.Item>
          <Form.Item name="workdays_only" label="Только будни" valuePropName="checked">
            <Switch />
          </Form.Item>
        </>
      ) : null}
    </>
  );
};
