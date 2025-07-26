import React from 'react';
import { Tooltip, Button } from 'antd';
import { QuestionCircleOutlined } from '@ant-design/icons';

interface HelpTooltipProps {
  title: string;
  content: string | React.ReactNode;
  placement?: 'top' | 'left' | 'right' | 'bottom' | 'topLeft' | 'topRight' | 'bottomLeft' | 'bottomRight' | 'leftTop' | 'leftBottom' | 'rightTop' | 'rightBottom';
  size?: 'small' | 'middle' | 'large';
}

const HelpTooltip: React.FC<HelpTooltipProps> = ({ 
  title, 
  content, 
  placement = 'right',
  size = 'small'
}) => {
  return (
    <Tooltip
      title={
        <div style={{ maxWidth: 300 }}>
          <div style={{ fontWeight: 'bold', marginBottom: 8 }}>{title}</div>
          <div>{content}</div>
        </div>
      }
      placement={placement}
      overlayStyle={{ maxWidth: 350 }}
    >
      <Button
        type="text"
        size={size}
        icon={<QuestionCircleOutlined />}
        style={{ 
          color: '#8c8c8c', 
          padding: 0,
          minWidth: 'auto',
          height: 'auto',
          marginLeft: 4
        }}
      />
    </Tooltip>
  );
};

export default HelpTooltip;
