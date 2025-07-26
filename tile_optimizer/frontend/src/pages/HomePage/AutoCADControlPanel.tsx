import React from 'react';
import { Card, Row, Col, Button, Select, Space, Badge, Alert, InputNumber, Tooltip } from 'antd';
import {
  GatewayOutlined,
  ReloadOutlined,
  ApiOutlined,
  QuestionCircleOutlined,
} from '@ant-design/icons';
import { useOptimizationStore } from '../../stores/optimizationStore';

const { Option } = Select;

export const AutoCADControlPanel: React.FC = () => {
  const {
    autocadVersions,
    selectedProgId,
    autocadStatus,
    isLoadingVersions,
    isConnecting,
    documents,
    activeDocument,
    selectionInfo,
    maxAngle,
    maxLength,
    fetchAutoCADVersions,
    setSelectedProgId,
    connectToAutoCAD,
    setActiveDocument,
    fetchAutoCADStatus,
    getPolygonFromSelection,
    setMaxAngle,
    setMaxLength,
  } = useOptimizationStore();

  const handleGetFromAutoCAD = async () => {
    await getPolygonFromSelection();
  };

  return (
    <Card
      title={(
        <Space>
          <GatewayOutlined />
          AutoCAD连接状态
          <Button
            type="text"
            size="small"
            icon={<ReloadOutlined />}
            onClick={fetchAutoCADStatus}
            loading={isConnecting}
          >
            刷新
          </Button>
        </Space>
      )}
      size="small"
      className="slide-up"
    >
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        {/* 版本选择和连接 */}
        <Row gutter={16} align="middle">
          <Col flex="300px">
            <Space>
              <span style={{ color: '#666', minWidth: '80px' }}>选择版本:</span>
              <Select
                value={selectedProgId}
                onChange={setSelectedProgId}
                placeholder="选择 AutoCAD 版本"
                style={{ width: 200 }}
                loading={isLoadingVersions}
                disabled={isConnecting}
              >
                {autocadVersions.map(version => (
                  <Option key={version.prog_id} value={version.prog_id}>
                    {version.name}
                  </Option>
                ))}
              </Select>
            </Space>
          </Col>
          <Col flex="auto">
            <Button
              type="primary"
              size="small"
              onClick={() => connectToAutoCAD()}
              loading={isConnecting}
              disabled={!selectedProgId || isLoadingVersions}
            >
              连接
            </Button>
          </Col>
        </Row>

        {/* 连接状态显示 */}
        <Row gutter={16} align="middle">
          <Col flex="auto">
            <Space size="large">
              <div>
                <Badge
                  status={autocadStatus?.connected ? 'success' : 'error'}
                  text={
                    <span style={{
                      color: autocadStatus?.connected ? '#52c41a' : '#ff4d4f',
                      fontWeight: 'bold'
                    }}>
                      {autocadStatus?.message || '检查中...'}
                    </span>
                  }
                />
              </div>
              {autocadStatus?.document && (
                <div>
                  <span style={{ color: '#666' }}>文档: </span>
                  <span>{autocadStatus.document.name}</span>
                </div>
              )}
            </Space>
          </Col>
        </Row>

        {/* 文档选择 */}
        {autocadStatus?.connected && documents.length > 0 && (
          <Row gutter={16} align="middle">
            <Col flex="300px">
              <Space>
                <span style={{ color: '#666', minWidth: '80px' }}>活动文档:</span>
                <Select
                  value={activeDocument}
                  onChange={(value) => setActiveDocument(value)}
                  placeholder="选择活动文档"
                  style={{ width: 200 }}
                  loading={isConnecting}
                >
                  {documents.map(doc => (
                    <Option key={doc.name} value={doc.name}>
                      {doc.name}
                    </Option>
                  ))}
                </Select>
              </Space>
            </Col>
          </Row>
        )}

        {/* 获取选择集操作 */}
        {autocadStatus?.connected && (
          <>
            {/* 智能离散化参数输入 */}
            <Row gutter={16} align="middle">
              <Col>
                <Space>
                  <span style={{ color: '#666' }}>最大拐角 (度):</span>
                  <Tooltip title="曲线转为折线时，每段折线之间允许的最大角度。越小越平滑。">
                    <QuestionCircleOutlined style={{ color: 'rgba(0,0,0,.45)' }} />
                  </Tooltip>
                </Space>
              </Col>
              <Col>
                <InputNumber
                  min={1}
                  max={45}
                  style={{ width: 100 }}
                  value={maxAngle}
                  onChange={(value) => setMaxAngle(value as number)}
                  step={1}
                />
              </Col>
            </Row>
            <Row gutter={16} align="middle">
              <Col>
                <Space>
                  <span style={{ color: '#666' }}>最大边长 (m):</span>
                   <Tooltip title="曲线转为折线时，每段折线的最大长度。用于控制过长曲线的精度。">
                    <QuestionCircleOutlined style={{ color: 'rgba(0,0,0,.45)' }} />
                  </Tooltip>
                </Space>
              </Col>
              <Col>
                <InputNumber
                  min={10}
                  max={10000}
                  style={{ width: 100 }}
                  value={maxLength}
                  onChange={(value) => setMaxLength(value as number)}
                  step={10}
                />
              </Col>
            </Row>
            
            <Row gutter={16} align="middle">
              <Col>
                <Button
                  size="small"
                  icon={<ApiOutlined />}
                  onClick={handleGetFromAutoCAD}
                  disabled={isConnecting}
                >
                  获取选中区域
                </Button>
              </Col>
              <Col>
                {/* 新的选择集状态显示 */}
                {selectionInfo === null && <span style={{ color: '#666' }}>请在AutoCAD中选择一个几何体后，点击按钮获取。</span>}
                {selectionInfo?.success === true && (
                  <Alert
                    message={
                      `获取成功: ${selectionInfo.data?.info.vertex_count}个顶点` +
                      (selectionInfo.data?.info.tessellation_stats ?
                        `, 最大边长: ${selectionInfo.data.info.tessellation_stats.max_length.toFixed(3)} m` : '') +
                      '。可以开始优化。'
                    }
                    type="success"
                    showIcon
                    style={{ padding: '4px 10px' }}
                  />
                )}
                {selectionInfo?.success === false && (
                  <Alert
                    message={`获取失败: ${selectionInfo.error}`}
                    type="error"
                    showIcon
                    style={{ padding: '4px 10px' }}
                  />
                )}
              </Col>
            </Row>
          </>
        )}
      </Space>
    </Card>
  );
};