import React from 'react';
import { Card, Form, Select, InputNumber } from 'antd';
import { FormInstance } from 'antd/lib/form';
import InfoTooltip from '../../components/InfoTooltip';

const { Option } = Select;

interface ConstraintSettingsPanelProps {
  form: FormInstance;
}

export const ConstraintSettingsPanel: React.FC<ConstraintSettingsPanelProps> = ({ form }) => {
  return (
    <Card title="约束条件" className="slide-up">
      <Form form={form} layout="vertical">
        <Form.Item name="min_brick_size" label={<>最小砖块尺寸 (mm)<InfoTooltip paramId="min_brick_size" /></>}>
          <InputNumber min={10} max={100} defaultValue={30} style={{ width: '100%' }}
            placeholder="小于此尺寸的砖块将被忽略" />
        </Form.Item>
        
        <Form.Item name="boundary_handling" label={<>边界处理<InfoTooltip paramId="boundary_handling" /></>}>
          <Select defaultValue="allow_partial" placeholder="选择边界处理方式">
            <Option value="allow_partial">允许切割砖块</Option>
            <Option value="whole_bricks_only">仅使用整砖</Option>
            <Option value="minimize_cuts">最小化切割</Option>
          </Select>
        </Form.Item>
        
        <Form.Item name="layout_pattern" label={<>铺装模式<InfoTooltip paramId="layout_pattern" /></>}>
          <Select defaultValue="running_bond" placeholder="选择铺装模式">
            <Option value="running_bond">错缝铺装</Option>
            <Option value="stack_bond">顺缝铺装</Option>
            <Option value="herringbone">人字形铺装</Option>
            <Option value="basket_weave">编织模式</Option>
          </Select>
        </Form.Item>
        
        <Form.Item name="allowed_rotation" label={<>允许旋转角度<InfoTooltip paramId="allowed_rotation" /></>}>
          <Select defaultValue="0" placeholder="选择允许的旋转角度">
            <Option value="0">不旋转 (0°)</Option>
            <Option value="90">90度旋转</Option>
            <Option value="45">45度旋转</Option>
            <Option value="any">任意角度</Option>
          </Select>
        </Form.Item>
      </Form>
    </Card>
  );
};