import React from 'react';
import { Card, Form, InputNumber, Space } from 'antd';
import { FormInstance } from 'antd/lib/form';
import InfoTooltip from '../../components/InfoTooltip';

interface ObjectiveSettingsPanelProps {
  form: FormInstance;
}

export const ObjectiveSettingsPanel: React.FC<ObjectiveSettingsPanelProps> = ({ form }) => {
  return (
    <Card title="优化目标" className="slide-up">
      <Form form={form} layout="vertical">
        <Form.Item
          name="objective_weights"
          label={<>优化目标权重<InfoTooltip paramId="objective_weights" /></>}
        >
          <Space direction="vertical" style={{ width: '100%' }}>
            <Form.Item
              name={['objective_weights', 'waste']}
              label={<>材料浪费率<InfoTooltip paramId="objective_weights.waste" /></>}
              style={{ marginBottom: 8 }}
            >
              <InputNumber min={0} max={100} step={10} defaultValue={70} addonAfter="%" style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item
              name={['objective_weights', 'wholeness']}
              label={<>整砖比例<InfoTooltip paramId="objective_weights.wholeness" /></>}
              style={{ marginBottom: 8 }}
            >
              <InputNumber min={0} max={100} step={10} defaultValue={15} addonAfter="%" style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item
              name={['objective_weights', 'complexity']}
              label={<>施工复杂度<InfoTooltip paramId="objective_weights.complexity" /></>}
              style={{ marginBottom: 8 }}
            >
              <InputNumber min={0} max={100} step={10} defaultValue={10} addonAfter="%" style={{ width: '100%' }} />
            </Form.Item>
             <Form.Item
              name={['objective_weights', 'coverage']}
              label={<>覆盖率<InfoTooltip paramId="objective_weights.coverage" /></>}
              style={{ marginBottom: 8 }}
            >
              <InputNumber min={0} max={100} step={10} defaultValue={5} addonAfter="%" style={{ width: '100%' }} />
            </Form.Item>
          </Space>
        </Form.Item>
      </Form>
    </Card>
  );
};