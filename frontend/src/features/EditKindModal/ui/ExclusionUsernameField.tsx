import { useEffect, useMemo, useState } from 'react';
import { Form } from 'antd';
import { UserPicker, buildLoginOptions, type Employee } from '@/entities/Employee';
import { Select } from '@/shared/ui/FormItems';
import './ExclusionUsernameField.css';

interface ExclusionUsernameFieldProps {
  disabled?: boolean;
}

/** Пикер сотрудника + выбор варианта логина (короткий / с @ из ответа HR). */
const ExclusionUsernameField = ({ disabled = false }: ExclusionUsernameFieldProps) => {
  const form = Form.useFormInstance();
  const username = Form.useWatch('username', form) as string | null | undefined;
  const [employee, setEmployee] = useState<Employee | null>(null);

  const loginOptions = useMemo(() => {
    const fromEmployee = buildLoginOptions(employee?.ad_login);
    if (fromEmployee.length > 0) {
      return fromEmployee;
    }
    return buildLoginOptions(username);
  }, [employee, username]);

  useEffect(() => {
    if (!employee) {
      return;
    }
    const options = buildLoginOptions(employee.ad_login);
    if (options.length === 1) {
      form.setFieldsValue({ username: options[0] });
      return;
    }
    if (options.length > 1) {
      const current = (form.getFieldValue('username') as string | null | undefined)?.trim();
      if (!current || !options.includes(current)) {
        form.setFieldsValue({ username: undefined });
      }
    }
  }, [employee, form]);

  const handleEmployeeChange = (next: Employee | null) => {
    setEmployee(next);
    if (!next) {
      form.setFieldsValue({ username: null });
    }
  };

  return (
    <div className="exclusion-username-field">
      <div className="exclusion-username-field-picker">
        <span className="exclusion-username-field-label">Сотрудник</span>
        <UserPicker
          value={employee}
          onChange={handleEmployeeChange}
          disabled={disabled}
          placeholder="Начните вводить ФИО"
        />
      </div>

      {loginOptions.length > 0 ? (
        <Form.Item
          name="username"
          label="Логин для исключения"
          rules={
            loginOptions.length > 1
              ? [{ required: true, message: 'Выберите, какой логин записать' }]
              : undefined
          }
        >
          <Select
            disabled={disabled || loginOptions.length === 1}
            placeholder="Выберите логин"
            allowClear
            options={loginOptions.map(login => ({ value: login, label: login }))}
          />
        </Form.Item>
      ) : (
        <Form.Item name="username" hidden>
          <input type="hidden" />
        </Form.Item>
      )}

      {!employee && !username ? (
        <p className="exclusion-username-field-hint">
          Можно не выбирать сотрудника — тогда исключение сработает по имени ПК или для всех.
        </p>
      ) : null}
    </div>
  );
};

export default ExclusionUsernameField;
