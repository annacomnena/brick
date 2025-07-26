import React from 'react';
import { Card, Form, Select, InputNumber, Row, Col } from 'antd';
import { FormInstance } from 'antd/lib/form';
import InfoTooltip from '../../components/InfoTooltip';

const { Option } = Select;

interface TileSettingsPanelProps {
  form: FormInstance;
}

export const TileSettingsPanel: React.FC<TileSettingsPanelProps> = ({ form }) => {
  return (
    <Card title="砖块规格" className="slide-up">
      <Form form={form} layout="vertical">
        <Form.Item label={<>预设规格<InfoTooltip paramId="preset" /></>} name="preset">
          <Select defaultValue="standard_200x100" placeholder="选择砖块规格">
            <Option value="standard_200x100">标准砖 (200×100mm)</Option>
            <Option value="standard_240x115">标准砖 (240×115mm)</Option>
            <Option value="modular_190x90">模数砖 (190×90mm)</Option>
            <Option value="jumbo_290x140">大砖 (290×140mm)</Option>
            <Option value="custom">自定义规格</Option>
          </Select>
        </Form.Item>
        
        <Row gutter={16}>
          <Col span={12}>
            <Form.Item label={<>砖块长度 (mm)<InfoTooltip paramId="brick_length" /></>} name="brick_length">
              <InputNumber min={50} max={500} defaultValue={200} style={{ width: '100%' }} />
            </Form.Item>
          </Col>
          <Col span={12}>
            <Form.Item label={<>砖块宽度 (mm)<InfoTooltip paramId="brick_width" /></>} name="brick_width">
              <InputNumber min={30} max={300} defaultValue={100} style={{ width: '100%' }} />
            </Form.Item>
          </Col>
        </Row>
        
        <Form.Item label={<>砂浆厚度 (mm)<InfoTooltip paramId="mortar_thickness" /></>} name="mortar_thickness">
          <InputNumber min={5} max={20} defaultValue={10} style={{ width: '100%' }} />
        </Form.Item>
      </Form>
    </Card>
  );
};