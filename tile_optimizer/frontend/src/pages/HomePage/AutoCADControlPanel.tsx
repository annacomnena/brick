import React, { useEffect } from 'react';
import { Card, Row, Col, Button, Select, Space, Badge, Alert, Tooltip, Radio } from 'antd';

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
    setSelectedProgId,
    connectToAutoCAD,
    setActiveDocument,
    fetchAutoCADStatus,
    getPolygonFromSelection,
    previewTessPreset,
    setPreviewTessPreset,
    geometryEngine,
    engineLoading,
    fetchGeometryEngine,
    selectedEngine,
    setSelectedEngine,
    dataAcqMode,
    setDataAcqMode,
  } = useOptimizationStore();

  useEffect(() => {
    fetchGeometryEngine();
  }, [fetchGeometryEngine]);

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
            {/* 几何引擎选择 */}
            <Row gutter={16} align="middle">
              <Col>
                <Space>
                  <span style={{ color: '#666' }}>几何引擎:</span>
                  <Tooltip title="用于裁剪/布尔运算的几何后端。OCC(高精度)、pyclipper(高性能)、shapely(灵活)。">
                    <QuestionCircleOutlined style={{ color: 'rgba(0,0,0,.45)' }} />
                  </Tooltip>
                </Space>
              </Col>
              <Col flex="auto">
                <Radio.Group
                  size="small"
                  optionType="button"
                  buttonStyle="solid"
                  value={selectedEngine}
                  onChange={(e) => setSelectedEngine(e.target.value)}
                  disabled={engineLoading}
                >
                  {(
                    geometryEngine
                      ? Object.keys(geometryEngine.engine_availability)
                      : ['pythonocc', 'pyclipper', 'shapely']
                  ).map((eng) => {
                    const available = geometryEngine ? !!geometryEngine.engine_availability[eng] : true;
                    const desc = geometryEngine?.engine_descriptions?.[eng] ?? (
                      eng === 'pythonocc'
                        ? 'OCC: 高精度曲线/布尔运算（适合含弧/圆）'
                        : eng === 'pyclipper'
                        ? 'pyclipper: 高性能整数几何布尔（适合大规模裁剪）'
                        : eng === 'shapely'
                        ? 'Shapely: 通用/灵活的几何库'
                        : eng
                    );
                    return (
                      <Tooltip key={eng} title={desc} placement="top" mouseEnterDelay={0.2}>
                        <span>
                          <Radio.Button
                            value={eng}
                            disabled={!available}
                          >
                            {eng}
                          </Radio.Button>
                        </span>
                      </Tooltip>
                    );
                  })}
                </Radio.Group>
              </Col>
            </Row>

            {/* 数据获取模式 */}
            <Row gutter={16} align="middle">
              <Col>
                <Space>
                  <span style={{ color: '#666' }}>数据获取模式:</span>
                  <Tooltip
                    title={
                      dataAcqMode === 'bulge'
                        ? '优选：以原始弧段(bulge)读取AutoCAD多段线，预览按“离散化质量”生成折线。优化阶段可直接利用弧段（如OCC），兼顾精度与预览性能。'
                        : '直接读取折线坐标（忽略弧段信息），不依赖弧段。适合数据源已是折线或仅需快速预览的场景。'
                    }
                  >
                    <QuestionCircleOutlined style={{ color: 'rgba(0,0,0,.45)' }} />
                  </Tooltip>
                </Space>
              </Col>
              <Col flex="auto">
                <Radio.Group
                  size="small"
                  optionType="button"
                  buttonStyle="solid"
                  value={dataAcqMode}
                  onChange={(e) => setDataAcqMode(e.target.value)}
                >
                  <Radio.Button value="bulge">bulge(保真)</Radio.Button>
                  <Radio.Button value="tessellated">tessellated(折线)</Radio.Button>
                </Radio.Group>
              </Col>
            </Row>

            {/* 预览离散化质量预设 */}
            <Row gutter={16} align="middle">
              <Col>
                <Space>
                  <span style={{ color: '#666' }}>离散化质量:</span>
                  <Tooltip title="控制预览折线的平滑度与精度。ultra最平滑，draft最快。">
                    <QuestionCircleOutlined style={{ color: 'rgba(0,0,0,.45)' }} />
                  </Tooltip>
                </Space>
              </Col>
              <Col flex="auto">
                <Radio.Group
                  size="small"
                  optionType="button"
                  buttonStyle="solid"
                  value={previewTessPreset}
                  onChange={(e) => setPreviewTessPreset(e.target.value)}
                >
                  <Radio.Button value="draft">draft</Radio.Button>
                  <Radio.Button value="normal">normal</Radio.Button>
                  <Radio.Button value="high">high</Radio.Button>
                  <Radio.Button value="ultra">ultra</Radio.Button>
                </Radio.Group>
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