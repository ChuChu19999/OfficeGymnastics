import { useMemo, useState } from 'react';
import { Form } from 'antd';
import { RegistrationPicker, type Registration } from '@/entities/Registration';
import { Input } from '@/shared/ui/FormItems';
import './ExclusionUsernameField.css';

interface ExclusionUsernameFieldProps {
  disabled?: boolean;
}

/** Пикер среди зарегистрированных пользователей: username + hostname из выбранной учётки. */
const ExclusionUsernameField = ({ disabled = false }: ExclusionUsernameFieldProps) => {
  const form = Form.useFormInstance();
  const username = Form.useWatch('username', form) as string | null | undefined;
  const hostname = Form.useWatch('hostname', form) as string | null | undefined;
  const [picked, setPicked] = useState<Registration | null>(null);

  const value = useMemo((): Registration | null => {
    if (picked) {
      return picked;
    }
    const login = username?.trim();
    const host = hostname?.trim();
    if (!login && !host) {
      return null;
    }
    return {
      id: `draft:${login ?? ''}:${host ?? ''}`,
      username: login ?? '',
      hostname: host ?? '',
      callback_base_url: '',
      last_seen_at: '',
      created_at: '',
      is_active: true,
      employee_full_name: login || host || '',
      employee_department: null,
      employee_division: null,
    };
  }, [picked, username, hostname]);

  const handleChange = (next: Registration | null) => {
    setPicked(next);
    if (!next) {
      form.setFieldsValue({ username: null, hostname: null });
      return;
    }
    form.setFieldsValue({
      username: next.username,
      hostname: next.hostname,
    });
  };

  return (
    <div className="exclusion-username-field">
      <div className="exclusion-username-field-picker">
        <span className="exclusion-username-field-label">Пользователь</span>
        <RegistrationPicker
          value={value}
          onChange={handleChange}
          disabled={disabled}
          placeholder="Начните вводить ФИО"
        />
      </div>

      <Form.Item
        name="username"
        hidden
        rules={[{ required: true, message: 'Выберите пользователя' }]}
      >
        <Input />
      </Form.Item>
      <Form.Item
        name="hostname"
        hidden
        rules={[{ required: true, message: 'Выберите пользователя' }]}
      >
        <Input />
      </Form.Item>

      {value ? (
        <p className="exclusion-username-field-hint">
          Учётная запись: {value.username || '—'} · ПК: {value.hostname || '—'}
        </p>
      ) : (
        <p className="exclusion-username-field-hint">
          Отображаются только зарегистрированные пользователи. Если учётных записей несколько —
          выберите нужную: имя компьютера подставится само.
        </p>
      )}
    </div>
  );
};

export default ExclusionUsernameField;
