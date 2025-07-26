import React from 'react';
import { Tooltip, Typography } from 'antd';
import { QuestionCircleOutlined } from '@ant-design/icons';
import { getParamDescription, ParameterDescription } from '../data/parameterDescriptions';

interface InfoTooltipProps {
  paramId: string;
  style?: React.CSSProperties;
}

const InfoTooltip: React.FC<InfoTooltipProps> = ({ paramId, style }) => {
  const paramInfo = getParamDescription(paramId);

  if (!paramInfo) {
    return null; // Or return a default 'not found' tooltip
  }

  const tooltipContent = (
    <div>
      <Typography.Title level={5} style={{ color: 'white', marginBottom: '8px' }}>{paramInfo.title}</Typography.Title>
      <Typography.Paragraph style={{ marginBottom: '4px' }}>{paramInfo.description}</Typography.Paragraph>
      {paramInfo.details && (
        <Typography.Paragraph style={{ fontSize: '12px', color: '#d9d9d9', margin: 0 }}>
          <strong>详细说明:</strong> {paramInfo.details}
        </Typography.Paragraph>
      )}
    </div>
  );

  return (
    <Tooltip title={tooltipContent} placement="top" overlayStyle={{ maxWidth: '400px' }}>
      <QuestionCircleOutlined style={{ marginLeft: 8, color: '#1890ff', cursor: 'help', ...style }} />
    </Tooltip>
  );
};

export default InfoTooltip;