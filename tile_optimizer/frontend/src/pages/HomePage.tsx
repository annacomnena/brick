import React, { useState, useEffect } from 'react';
import { Row, Col, Button, Form, Divider, Typography, Modal } from 'antd';
import { useNavigate } from 'react-router-dom';
import {
  SettingOutlined,
  FileTextOutlined,
  ExperimentOutlined,
  CloudSyncOutlined,
} from '@ant-design/icons';
import { useOptimizationStore } from '../stores/optimizationStore';
import { AutoCADControlPanel } from './HomePage/AutoCADControlPanel';
import { TileSettingsPanel } from './HomePage/TileSettingsPanel';
import { AlgorithmSettingsPanel } from './HomePage/AlgorithmSettingsPanel';
import { ObjectiveSettingsPanel } from './HomePage/ObjectiveSettingsPanel';
import { ConstraintSettingsPanel } from './HomePage/ConstraintSettingsPanel';
import SystemTestModal from './HomePage/SystemTestModal';

const { Title } = Typography;

const HomePage: React.FC = () => {
  const navigate = useNavigate();
  const [form] = Form.useForm();
  const [optimizeMethod, setOptimizeMethod] = useState('grid_search');
  const [systemTestModalVisible, setSystemTestModalVisible] = useState(false);
  
  // 全局状态管理
  const {
    fetchAutoCADVersions,
    fetchAutoCADStatus,
  } = useOptimizationStore();

  // 页面加载时检查AutoCAD状态和版本
  useEffect(() => {
    fetchAutoCADStatus();
    fetchAutoCADVersions();
  }, [fetchAutoCADVersions, fetchAutoCADStatus]);

  const handleHealthCheck = async () => {
    try {
      const response = await fetch('/api/health');
      const data = await response.json();
      if (response.ok && data.status === 'healthy') {
        Modal.success({
          title: '网络连通性测试成功',
          content: `服务器状态: ${data.status}, 版本: ${data.version}`,
        });
      } else {
        throw new Error(data.error || '服务器返回了非健康状态');
      }
    } catch (error) {
      Modal.error({
        title: '网络连通性测试失败',
        content: error instanceof Error ? error.message : '未知错误',
      });
    }
  };

  const handleStartOptimization = () => {
    navigate('/optimize');
  };

  const handleViewResults = () => {
    navigate('/result');
  };

  return (
    <div className="page-container fade-in">
      <div className="page-header">
        <Title level={1} className="page-title" style={{ color: 'white', margin: 0 }}>
          砖块铺装优化系统
        </Title>
      </div>

      <div className="page-content">
        {/* AutoCAD连接状态面板 */}
        <Row gutter={[24, 24]} style={{ marginBottom: 24 }}>
          <Col span={24}>
            <AutoCADControlPanel />
          </Col>
        </Row>
        
        <Row gutter={[24, 24]}>

          {/* 优化算法设置 */}
          <Col xs={24} lg={12}>
            <AlgorithmSettingsPanel
              form={form}
              optimizeMethod={optimizeMethod}
              setOptimizeMethod={setOptimizeMethod}
            />
          </Col>

          {/* 优化目标设置 */}
          <Col xs={24} lg={12}>
            <ObjectiveSettingsPanel form={form} />
          </Col>

          {/* 约束条件设置 */}
          <Col xs={24} lg={12}>
            <ConstraintSettingsPanel form={form} />
          </Col>
        </Row>

        <Divider />
        
        {/* 操作按钮 */}
        <Row gutter={[16, 16]} style={{ marginTop: 24 }}>
          <Col xs={24} sm={6}>
            <Button
              type="default"
              size="large"
              icon={<SettingOutlined />}
              onClick={handleStartOptimization}
              style={{ width: '100%' }}
            >
              手动绘制区域/开始优化
            </Button>
          </Col>
          <Col xs={24} sm={6}>
            <Button
              type="default"
              size="large"
              icon={<FileTextOutlined />}
              onClick={handleViewResults}
              style={{ width: '100%' }}
            >
              查看历史结果
            </Button>
          </Col>
          <Col xs={24} sm={6}>
            <Button
              type="default"
              size="large"
              icon={<ExperimentOutlined />}
              onClick={() => setSystemTestModalVisible(true)}
              style={{ width: '100%' }}
            >
              系统测试
            </Button>
          </Col>
           <Col xs={24} sm={6}>
            <Button
              type="dashed"
              size="large"
              icon={<CloudSyncOutlined />}
              onClick={handleHealthCheck}
              style={{ width: '100%' }}
            >
              网络连通性测试
            </Button>
          </Col>
        </Row>
        
        <SystemTestModal
          visible={systemTestModalVisible}
          onClose={() => setSystemTestModalVisible(false)}
        />
      </div>
    </div>
  );
};

export default HomePage;
