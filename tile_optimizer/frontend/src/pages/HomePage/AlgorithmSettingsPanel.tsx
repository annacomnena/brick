import React from 'react';
import { Card, Form, Select, InputNumber, Radio, Space } from 'antd';
import { FormInstance } from 'antd/lib/form';
import InfoTooltip from '../../components/InfoTooltip';

interface AlgorithmSettingsPanelProps {
  form: FormInstance;
  optimizeMethod: string;
  setOptimizeMethod: (method: string) => void;
}

export const AlgorithmSettingsPanel: React.FC<AlgorithmSettingsPanelProps> = ({ form, optimizeMethod, setOptimizeMethod }) => {
  return (
    <Card title="优化算法" className="slide-up">
      <Form form={form} layout="vertical">
        <Form.Item name="optimize_method" label={<>优化算法<InfoTooltip paramId="optimize_method" /> </>}>
          <Radio.Group value={optimizeMethod} onChange={(e) => setOptimizeMethod(e.target.value)}>
            <Space direction="vertical">
              <Radio value="grid_search">网格搜索</Radio>
              <Radio value="random_search">随机搜索</Radio>
              <Radio value="genetic_algorithm">遗传算法</Radio>
            </Space>
          </Radio.Group>
        </Form.Item>

        {optimizeMethod === 'genetic_algorithm' && (
          <>
            <Form.Item name="genetic_algorithm_population" label={<>种群大小<InfoTooltip paramId="genetic_algorithm_population" /> </>}>
              <InputNumber min={10} max={500} defaultValue={50} style={{ width: '100%' }} />
            </Form.Item>

            <Form.Item name="genetic_algorithm_generations" label={<>迭代代数<InfoTooltip paramId="genetic_algorithm_generations" /> </>}>
              <InputNumber min={10} max={1000} defaultValue={100} style={{ width: '100%' }} />
            </Form.Item>
          </>
        )}
      </Form>
    </Card>
  );
};