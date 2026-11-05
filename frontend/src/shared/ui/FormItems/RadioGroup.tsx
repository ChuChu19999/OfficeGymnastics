import type { ComponentProps } from 'react';
import { Radio as AntRadio } from 'antd';

type RadioGroupProps = ComponentProps<typeof AntRadio.Group>;

const RadioGroup = (props: RadioGroupProps) => {
  return <AntRadio.Group {...props} />;
};

export default RadioGroup;
