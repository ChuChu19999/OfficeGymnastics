import { forwardRef, useId, type HTMLAttributes, type ReactNode } from 'react';
import { BiInfoCircle } from 'react-icons/bi';
import { Popover } from '../Popover';
import { Tooltip } from '../Tooltip';
import './FormField.css';

type FormFieldLabelMode = 'control' | 'group';

interface FormFieldProps {
  label: ReactNode;
  labelClassName?: string;
  itemClassName?: string;
  error?: ReactNode;
  fieldId?: string;
  /** control — htmlFor на focusable control; group — aria-labelledby для составного блока (upload и т.п.). */
  labelMode?: FormFieldLabelMode;
  /** Подсказка у label (иконка); ReactNode со ссылкой — через Popover по документации Ant Design. */
  tooltip?: ReactNode;
  children: (fieldId: string, labelId: string) => ReactNode;
}

/** Триггер для Tooltip/Popover: пробрасывает события и ref (FAQ Ant Design). */
const FieldHintTrigger = forwardRef<HTMLSpanElement, HTMLAttributes<HTMLSpanElement>>(
  function FieldHintTrigger(props, ref) {
    return (
      <span
        ref={ref}
        className="form-field-tooltip-trigger"
        aria-label="Подсказка"
        tabIndex={0}
        {...props}
      >
        <BiInfoCircle size={16} className="form-field-tooltip-icon" aria-hidden />
      </span>
    );
  }
);

/** Поле формы с связанным label (htmlFor или aria-labelledby). */
export function FormField({
  label,
  labelClassName,
  itemClassName,
  error,
  fieldId: fieldIdProp,
  labelMode = 'control',
  tooltip,
  children,
}: FormFieldProps) {
  const generatedId = useId();
  const fieldId = fieldIdProp ?? generatedId;
  const labelId = `${fieldId}-label`;

  let hint: ReactNode = null;
  if (tooltip) {
    hint =
      typeof tooltip === 'string' ? (
        <Tooltip title={tooltip}>
          <FieldHintTrigger />
        </Tooltip>
      ) : (
        <Popover content={tooltip}>
          <FieldHintTrigger />
        </Popover>
      );
  }

  return (
    <div className={itemClassName}>
      <label
        id={labelMode === 'group' ? labelId : undefined}
        className={labelClassName}
        htmlFor={labelMode === 'control' ? fieldId : undefined}
      >
        <span className="form-field-label-inner">
          {label}
          {hint}
        </span>
      </label>
      {children(fieldId, labelId)}
      {error}
    </div>
  );
}
