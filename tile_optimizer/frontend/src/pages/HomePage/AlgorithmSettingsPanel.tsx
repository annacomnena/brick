import React, { useState, useEffect } from 'react';
import { Card, Form, Select, InputNumber, Radio, Space, Tag } from 'antd';
import { FormInstance } from 'antd/lib/form';
import InfoTooltip from '../../components/InfoTooltip';
import { api } from '../../services/api';

interface AlgorithmSettingsPanelProps {
  form: FormInstance;
  optimizeMethod: string;
  setOptimizeMethod: (method: string) => void;
}

export const AlgorithmSettingsPanel: React.FC<AlgorithmSettingsPanelProps> = ({ form, optimizeMethod, setOptimizeMethod }) => {
  const [gpuEnabled, setGpuEnabled] = useState(false);

  useEffect(() => {
    // 组件加载时检查后端 GPU 状态
    const checkGpuStatus = async () => {
      try {
        const response = await api.get('/status');
        if (response.data.success && response.data.data.gpu_enabled) {
          setGpuEnabled(true);
        }
      } catch (error) {
        console.error("Failed to fetch GPU status:", error);
      }
    };
    checkGpuStatus();
  }, []);

  return (
    <Card title="优化算法" className="slide-up">
      <Form form={form} layout="vertical">
        <Form.Item name="optimize_method" label={<>优化算法<InfoTooltip paramId="optimize_method" /> </>}>
          <Radio.Group value={optimizeMethod} onChange={(e) => setOptimizeMethod(e.target.value)}>
            <Space direction="vertical">
              <Radio value="grid">网格搜索 (CPU)</Radio>
              <Radio value="random">随机搜索 (CPU)</Radio>
              {gpuEnabled && (
                <>
                  <Radio value="grid_gpu">网格搜索 (GPU) <Tag color="green">推荐</Tag></Radio>
                  <Radio value="random_gpu">随机搜索 (GPU) <Tag color="green">推荐</Tag></Radio>
                </>
              )}
              <Radio value="genetic">遗传算法 (CPU)</Radio>
            </Space>
          </Radio.Group>
        </Form.Item>

        {optimizeMethod === 'genetic' && (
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