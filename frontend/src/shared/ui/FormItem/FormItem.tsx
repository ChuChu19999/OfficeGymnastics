import React, { cloneElement, forwardRef, isValidElement, useId, type HTMLAttributes } from 'react';
import { BiInfoCircle } from 'react-icons/bi';
import { Divider } from '../Divider';
import { Form } from '../Form';
import { Popover } from '../Popover';
import { Tooltip } from '../Tooltip';
import './FormItem.css';

interface FormItemProps extends React.ComponentProps<typeof Form.Item> {
  title?: React.ReactNode;
  divider?: boolean;
  tooltip?: React.ReactNode;
  controlId?: string;
  children?: React.ReactNode;
}

/** Триггер для Tooltip/Popover: пробрасывает события и ref (FAQ Ant Design). */
const ItemHintTrigger = forwardRef<HTMLSpanElement, HTMLAttributes<HTMLSpanElement>>(
  function ItemHintTrigger(props, ref) {
    return (
      <span
        ref={ref}
        className="form-item-tooltip-trigger"
        aria-label="Подсказка"
        tabIndex={0}
        {...props}
      >
        <BiInfoCircle size={16} className="form-item-tooltip-icon" aria-hidden />
      </span>
    );
  }
);

const FormItem = ({
  title,
  divider,
  tooltip,
  children,
  controlId: controlIdProp,
  ...formItemProps
}: FormItemProps) => {
  const generatedId = useId();
  const controlId = controlIdProp ?? generatedId;
  const control = isValidElement(children)
    ? cloneElement(children as React.ReactElement<{ id?: string }>, { id: controlId })
    : children;

  let hint: React.ReactNode = null;
  if (tooltip) {
    hint =
      typeof tooltip === 'string' ? (
        <Tooltip title={tooltip}>
          <ItemHintTrigger />
        </Tooltip>
      ) : (
        <Popover content={tooltip}>
          <ItemHintTrigger />
        </Popover>
      );
  }

  return (
    <>
      <div className="form-item-container">
        {title ? (
          <label className="form-item-label" htmlFor={controlId}>
            {title}
            {hint}
          </label>
        ) : null}

        <Form.Item {...formItemProps} className="form-item-field">
          {control}
        </Form.Item>
      </div>

      {divider ? <Divider type="horizontal" /> : null}
    </>
  );
};

export default FormItem;
