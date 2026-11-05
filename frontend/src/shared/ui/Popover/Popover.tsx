import { Popover as AntPopover, theme } from 'antd';
import type { PopoverProps } from 'antd';

/** Обёртка antd Popover: для подсказок со ссылками; по умолчанию темный фон как у Tooltip. */
const Popover = ({
  mouseLeaveDelay = 0.4,
  trigger = 'hover',
  placement = 'right',
  color,
  styles,
  ...props
}: PopoverProps) => {
  const { token } = theme.useToken();
  const resolvedColor = color ?? token.colorBgSpotlight;
  const darkHint = color === undefined;
  return (
    <AntPopover
      mouseLeaveDelay={mouseLeaveDelay}
      trigger={trigger}
      placement={placement}
      color={resolvedColor}
      styles={
        darkHint
          ? {
              ...styles,
              body: {
                color: token.colorTextLightSolid,
                ...styles?.body,
              },
            }
          : styles
      }
      {...props}
    />
  );
};

export default Popover;
