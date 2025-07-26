import React, { useState, useEffect, useCallback } from 'react';
import { Card, Row, Col, Button, Typography, Space, Statistic, Progress, Tabs, Table, message, Tag } from 'antd';
import type { TableProps } from 'antd';
import { Stage, Layer, Line } from 'react-konva';
import { DownloadOutlined, ReloadOutlined, LeftOutlined, EyeOutlined, UploadOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { Tooltip, ResponsiveContainer, PieChart, Pie, Cell } from 'recharts';
import { useOptimizationStore } from '../stores/optimizationStore';
import { exportResultAsDxf, getOptimizationResults, getResultLayout, getOptimizationResult, drawLayoutInAutoCAD } from '../services/api';

const { Title, Text, Paragraph } = Typography;
const { TabPane } = Tabs;

// 定义结果表格的数据类型
interface ResultRow {
  id: number; // 使用数据库ID作为唯一标识
  key: string;
  score: number;
  metrics: any;
  params: any;
}

const ResultPage: React.FC = () => {
  const navigate = useNavigate();
  const { result, polygon, taskId, setResult } = useOptimizationStore();
  const [isExporting, setIsExporting] = useState(false);
  const [isWritingToCad, setIsWritingToCad] = useState(false);

  // --- 状态 ---
  const [tableData, setTableData] = useState<ResultRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [pagination, setPagination] = useState({
    current: 1,
    pageSize: 20,
    total: 0,
  });
  const [sorter, setSorter] = useState({
    field: 'score',
    order: 'descend',
  });
  const [activeLayout, setActiveLayout] = useState<{ id: number; layout: any } | null>(null);
  const [layoutLoading, setLayoutLoading] = useState(false);
  // --- 状态新增结束 ---

  // --- 数据获取逻辑 ---
  const fetchAndSetLayout = async (itemId: number) => {
    setLayoutLoading(true);
    try {
      const res = await getResultLayout(itemId);
      if (res.success) {
        setActiveLayout({ id: itemId, layout: res.layout });
      } else {
        message.error(`加载布局失败: ${res.error}`);
        setActiveLayout(null); // 加载失败时清空布局
      }
    } catch (e) {
      message.error('网络错误：加载布局失败');
      setActiveLayout(null);
    } finally {
      setLayoutLoading(false);
    }
  };

  const fetchResults = useCallback(async (page: number, pageSize: number, sortField: string, sortOrder: string) => {
    if (!taskId) return;
    setLoading(true);
    try {
      const response = await getOptimizationResults(taskId, page, pageSize, sortField, sortOrder);
      if (response.success) {
        setTableData(response.data.results.map((r: any) => ({ ...r, key: r.id.toString() })));
        setPagination(prev => ({ ...prev, total: response.data.total, current: page, pageSize: pageSize }));

        // 自动加载最佳方案的布局
        if (page === 1 && sortField === 'score' && sortOrder.startsWith('descend')) {
          const bestResult = response.data.results[0];
          if (bestResult) {
            fetchAndSetLayout(bestResult.id);
          } else {
            setActiveLayout(null); // 如果没有结果，则清空布局
          }
        }
      } else {
        message.error(`获取详细结果失败: ${response.error}`);
      }
    } catch (error) {
      message.error('请求详细结果时发生网络错误');
    } finally {
      setLoading(false);
    }
  }, [taskId]);

  // 获取历史任务的结果摘要
  const fetchTaskResult = useCallback(async (id: string) => {
    try {
      const response = await getOptimizationResult(id);
      if (response.success && response.data) {
        setResult(response.data);
      } else {
        console.error('获取任务结果失败:', response.error);
      }
    } catch (error) {
      console.error('获取任务结果失败:', error);
    }
  }, [setResult]);

  useEffect(() => {
    // 组件加载时，如果存在taskId，则获取结果摘要和详细数据
    if (taskId) {
      // 如果没有result数据，先获取结果摘要
      if (!result) {
        fetchTaskResult(taskId);
      }
      // 获取详细结果列表
      fetchResults(pagination.current, pagination.pageSize, sorter.field, sorter.order);
    }
  }, [taskId, result, fetchTaskResult]); // 在 taskId 或 result 变化时触发

  const handleTableChange: TableProps<ResultRow>['onChange'] = (newPagination, filters, newSorter) => {
    const { current, pageSize } = newPagination;
    const sorterResult = newSorter as any; // antd 的 sorter 类型比较复杂，这里简化处理
    
    // 修复排序字段和排序顺序的逻辑
    const field = sorterResult.field;
    // 如果 field 是数组 (e.g., ['metrics', 'waste_ratio']), 取最后一个元素作为 key
    const sortField = Array.isArray(field) ? field[field.length - 1] : field || 'score';
    // 直接使用 antd 的排序顺序 ('ascend'/'descend')，与后端保持一致
    const sortOrder = sorterResult.order || 'descend';

    const page = current ?? 1;
    const size = pageSize ?? 20;

    // 更新状态并重新获取数据
    setPagination(prev => ({ ...prev, current: page, pageSize: size }));
    setSorter({ field: sortField, order: sortOrder });
    fetchResults(page, size, sortField, sortOrder);
  };
  // --- 数据获取逻辑结束 ---

  if (!result) {
    return (
      <div className="page-container fade-in">
        <div className="page-content" style={{ textAlign: 'center', padding: '100px 0' }}>
          <Title level={3}>暂无优化结果</Title>
          <Paragraph>请先完成优化设计</Paragraph>
          <Button type="primary" onClick={() => navigate('/optimize')}>
            去优化设计
          </Button>
        </div>
      </div>
    );
  }

  const { metrics, parameters, report } = result;

  // 主按钮的导出DXF函数
  const handleExportDxf = async () => {
    if (!activeLayout) {
      message.warning('请先预览一个方案');
      return;
    }
    setIsExporting(true);
    try {
      const blob = await exportResultAsDxf(activeLayout.id);
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `layout_result_${activeLayout.id}.dxf`);
      document.body.appendChild(link);
      link.click();
      link.parentNode?.removeChild(link);
      window.URL.revokeObjectURL(url);
      message.success(`方案 #${activeLayout.id} 的DXF文件已开始下载。`);
    } catch (error: any) {
      console.error('DXF export failed:', error);
      if (error.response && error.response.data instanceof Blob) {
        const reader = new FileReader();
        reader.onload = () => {
          try {
            const errorJson = JSON.parse(reader.result as string);
            message.error(`导出失败: ${errorJson.error || '未知错误'}`);
          } catch (e) {
            message.error('导出失败，无法解析错误信息。');
          }
        };
        reader.readAsText(error.response.data);
      } else {
        message.error(`导出失败: ${error.response?.data?.error || error.message || '未知网络错误'}`);
      }
    } finally {
      setIsExporting(false);
    }
  };

  // 主按钮的回写AutoCAD函数
  const handleDrawInAutoCAD = async () => {
    if (!activeLayout) {
      message.warning('请先预览一个方案');
      return;
    }
    setIsWritingToCad(true);
    try {
      const response = await drawLayoutInAutoCAD(activeLayout.id);
      if (response.success) {
        message.success(response.message || '成功回写到AutoCAD');
      } else {
        message.error(response.error || '回写失败');
      }
    } catch (error: any) {
      message.error(`回写失败: ${error.response?.data?.error || error.message || '未知网络错误'}`);
    } finally {
      setIsWritingToCad(false);
    }
  };

  // 指标数据
  const metricsData = [
    {
      title: '综合评分',
      value: (metrics.composite_score * 100).toFixed(1),
      suffix: '分',
      status: metrics.composite_score > 0.8 ? 'success' : metrics.composite_score > 0.6 ? 'normal' : 'exception',
    },
    {
      title: '材料浪费率',
      value: (metrics.waste_ratio * 100).toFixed(1),
      suffix: '%',
      status: metrics.waste_ratio < 0.1 ? 'success' : metrics.waste_ratio < 0.2 ? 'normal' : 'exception',
    },
    {
      title: '整砖比例',
      value: (metrics.full_tile_ratio * 100).toFixed(1),
      suffix: '%',
      status: metrics.full_tile_ratio > 0.8 ? 'success' : metrics.full_tile_ratio > 0.6 ? 'normal' : 'exception',
    },
    {
      title: '覆盖率',
      value: (metrics.coverage_ratio * 100).toFixed(1),
      suffix: '%',
      status: metrics.coverage_ratio > 0.9 ? 'success' : metrics.coverage_ratio > 0.8 ? 'normal' : 'exception',
    },
  ];

  // 饼图数据
  const pieData = [
    { name: '整砖', value: activeLayout?.layout?.full_tiles?.length || 0, color: '#52c41a' },
    { name: '裁切砖', value: activeLayout?.layout?.cut_tiles?.length || 0, color: '#faad14' },
  ];

  // 参数表格数据
  const paramColumns = [
    { title: '参数', dataIndex: 'key', key: 'key' },
    { title: '值', dataIndex: 'value', key: 'value' },
    { title: '单位', dataIndex: 'unit', key: 'unit' },
  ];

  const paramData = [
    { key: '砖块宽度', value: (parameters.tile_width * 10), unit: 'mm' },
    { key: '砖块高度', value: (parameters.tile_height * 10), unit: 'mm' },
    { key: '旋转角度', value: (parameters.angle * 180 / Math.PI).toFixed(1), unit: '度' },
    { key: 'X偏移', value: (parameters.offset_x * 10), unit: 'mm' },
    { key: 'Y偏移', value: (parameters.offset_y * 10), unit: 'mm' },
    { key: '砖缝间隙', value: (parameters.gap * 10), unit: 'mm' },
  ];

  // 渲染布局可视化
  const renderLayout = () => {
    if (layoutLoading) {
      return <div style={{ textAlign: 'center', padding: '50px' }}>正在加载布局...</div>;
    }
    if (!activeLayout) {
      return <div style={{ textAlign: 'center', padding: '50px' }}>没有可显示的布局</div>;
    }

    const stageWidth = 600;
    const stageHeight = 400;
    const padding = 20; // 边距

    const allTiles = [...(activeLayout.layout.full_tiles || []), ...(activeLayout.layout.cut_tiles || [])];

    if (allTiles.length === 0) {
      return <div style={{ textAlign: 'center', padding: '50px' }}>当前方案未铺设任何砖块</div>;
    }

    // 1. 计算边界
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    allTiles.forEach(tile => {
      minX = Math.min(minX, tile.bounds[0][0]);
      minY = Math.min(minY, tile.bounds[0][1]);
      maxX = Math.max(maxX, tile.bounds[1][0]);
      maxY = Math.max(maxY, tile.bounds[2][1]);
    });

    const layoutWidth = maxX - minX;
    const layoutHeight = maxY - minY;

    if (layoutWidth <= 0 || layoutHeight <= 0) {
      return <div style={{ textAlign: 'center', padding: '50px' }}>布局尺寸无效</div>;
    }

    // 2. 计算缩放比例
    const scaleX = (stageWidth - padding * 2) / layoutWidth;
    const scaleY = (stageHeight - padding * 2) / layoutHeight;
    const scale = Math.min(scaleX, scaleY);

    // 3. 计算位移
    const offsetX = (stageWidth - layoutWidth * scale) / 2;
    const offsetY = (stageHeight - layoutHeight * scale) / 2;

    return (
      <Stage width={stageWidth} height={stageHeight}>
        <Layer>
          {allTiles.map((tile: any, index: number) => {
            const isFull = index < (activeLayout.layout.full_tiles?.length || 0);

            // 将砖块的每个顶点进行变换
            const points = tile.bounds.flatMap((p: any) => {
              const x = (p[0] - minX) * scale + offsetX;
              // Y轴翻转的核心逻辑
              const y = stageHeight - ((p[1] - minY) * scale + offsetY);
              return [x, y];
            });

            return (
              <Line
                key={`${isFull ? 'full' : 'cut'}-${index}`}
                points={points}
                closed={true}
                fill={isFull ? "#52c41a" : "#faad14"}
                stroke="#fff"
                strokeWidth={0.5}
                opacity={0.9}
              />
            );
          })}
        </Layer>
      </Stage>
    );
  };

  return (
    <div className="page-container fade-in">
      <div className="page-header">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div>
            <Title level={2} className="page-title" style={{ color: 'white', margin: 0 }}>
              优化结果
            </Title>
            <Text className="page-description" style={{ color: 'rgba(255,255,255,0.9)' }}>
              查看详细的优化分析报告和可视化结果
            </Text>
          </div>
          <Space>
            <Button 
              icon={<LeftOutlined />} 
              onClick={() => navigate('/optimize')}
              style={{ color: 'white', borderColor: 'white' }}
            >
              返回设计
            </Button>
          </Space>
        </div>
      </div>

      <div className="page-content">
        {/* 核心指标 */}
        <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
          {metricsData.map((metric, index) => (
            <Col xs={12} sm={6} key={index}>
              <Card>
                <Statistic
                  title={metric.title}
                  value={metric.value}
                  suffix={metric.suffix}
                  valueStyle={{ 
                    color: metric.status === 'success' ? '#52c41a' : 
                           metric.status === 'exception' ? '#ff4d4f' : '#1890ff' 
                  }}
                />
              </Card>
            </Col>
          ))}
        </Row>

        <Tabs defaultActiveKey="1">
          <TabPane tab="最佳方案预览" key="1">
            <Row gutter={[24, 24]}>
              <Col xs={24} lg={16}>
                <Card title="铺装布局" className="canvas-container">
                  <div className="canvas-content">
                    {renderLayout()}
                  </div>
                </Card>
              </Col>
              <Col xs={24} lg={8}>
                <Card title="砖块分布">
                  <ResponsiveContainer width="100%" height={200}>
                    <PieChart>
                      <Pie
                        data={pieData}
                        cx="50%"
                        cy="50%"
                        outerRadius={80}
                        dataKey="value"
                        label={({ name, value }) => `${name}: ${value}`}
                      >
                        {pieData.map((entry, index) => (
                          <Cell key={`cell-${index}`} fill={entry.color} />
                        ))}
                      </Pie>
                      <Tooltip />
                    </PieChart>
                  </ResponsiveContainer>
                  
                  <div style={{ marginTop: 16 }}>
                    <Space direction="vertical" style={{ width: '100%' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                        <Text>总砖块数:</Text>
                        <Text strong>{activeLayout?.layout?.total_tiles || 0}</Text>
                      </div>
                      <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                        <Text>整砖数:</Text>
                        <Text strong style={{ color: '#52c41a' }}>{activeLayout?.layout?.full_tiles?.length || 0}</Text>
                      </div>
                      <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                        <Text>裁切砖数:</Text>
                        <Text strong style={{ color: '#faad14' }}>{activeLayout?.layout?.cut_tiles?.length || 0}</Text>
                      </div>
                    </Space>
                  </div>
                </Card>
              </Col>
            </Row>
          </TabPane>

          <TabPane tab={`所有结果 (${pagination.total})`} key="2">
            <Row gutter={[16, 16]}>
              <Col xs={24} lg={14}>
                <Card title="所有评估结果列表">
                  <Table
                columns={[
                  {
                    title: '综合得分',
                    dataIndex: 'score',
                    key: 'score',
                    sorter: true,
                    defaultSortOrder: 'descend',
                    render: (score) => <strong>{score.toFixed(3)}</strong>,
                    width: 120,
                    fixed: 'left',
                  },
                  {
                    title: '废料率',
                    dataIndex: ['metrics', 'waste_ratio'],
                    key: 'waste_ratio',
                    sorter: true,
                    render: (ratio) => `${(ratio * 100).toFixed(1)}%`,
                  },
                  {
                    title: '整砖率',
                    dataIndex: ['metrics', 'full_tile_ratio'],
                    key: 'full_tile_ratio',
                    sorter: true,
                    render: (ratio) => `${(ratio * 100).toFixed(1)}%`,
                  },
                  {
                    title: '角度 (°)',
                    dataIndex: ['params', 'angle'],
                    key: 'angle',
                    sorter: true,
                    render: (rad) => (rad * 180 / Math.PI).toFixed(1),
                  },
                  {
                    title: 'X偏移 (mm)',
                    dataIndex: ['params', 'offset_x'],
                    key: 'offset_x',
                    sorter: true,
                    render: (cm) => (cm * 10).toFixed(1),
                  },
                  {
                    title: 'Y偏移 (mm)',
                    dataIndex: ['params', 'offset_y'],
                    key: 'offset_y',
                    sorter: true,
                    render: (cm) => (cm * 10).toFixed(1),
                  },
                  {
                    title: '砖缝 (mm)',
                    dataIndex: ['params', 'gap'],
                    key: 'gap',
                    sorter: true,
                    render: (cm) => (cm * 10).toFixed(1),
                  },
                  {
                    title: '操作',
                    key: 'actions',
                    width: 80,
                    fixed: 'right',
                    render: (_, record) => (
                      <Button
                        type="primary"
                        size="small"
                        icon={<EyeOutlined />}
                        onClick={(e) => {
                          e.stopPropagation(); // 阻止事件冒泡，避免触发行点击事件
                          fetchAndSetLayout(record.id);
                        }}
                        title="预览布局"
                      >
                        预览
                      </Button>
                    ),
                  },
                ]}
                dataSource={tableData}
                pagination={pagination}
                loading={loading}
                onChange={handleTableChange}
                scroll={{ x: 1000 }}
                size="small"
                onRow={(record) => ({
                  onClick: () => {
                    // 点击行时，加载并显示对应的布局
                    fetchAndSetLayout(record.id);
                  },
                })}
                  />
                </Card>
              </Col>
              <Col xs={24} lg={10}>
                <Card title="方案预览">
                  <div style={{ textAlign: 'center', minHeight: '400px' }}>
                    {renderLayout()}
                  </div>
                  {activeLayout && (
                    <div style={{ marginTop: '16px', padding: '12px', background: '#f5f5f5', borderRadius: '4px' }}>
                      <Space direction="vertical" size="small" style={{ width: '100%' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                          <Text>总砖块数:</Text>
                          <Text strong>{activeLayout?.layout?.total_tiles || 0}</Text>
                        </div>
                        <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                          <Text>整砖数:</Text>
                          <Text strong style={{ color: '#52c41a' }}>{activeLayout?.layout?.full_tiles?.length || 0}</Text>
                        </div>
                        <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                          <Text>裁切砖数:</Text>
                          <Text strong style={{ color: '#faad14' }}>{activeLayout?.layout?.cut_tiles?.length || 0}</Text>
                        </div>
                        <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                          <Text>整砖率:</Text>
                          <Text strong>{activeLayout?.layout?.full_tile_ratio ? `${(activeLayout.layout.full_tile_ratio * 100).toFixed(1)}%` : 'N/A'}</Text>
                        </div>
                      </Space>
                    </div>
                  )}
                </Card>
              </Col>
            </Row>
          </TabPane>

          <TabPane tab="最佳方案参数" key="3">
            <Row gutter={[24, 24]}>
              <Col xs={24} lg={12}>
                <Card title="优化参数">
                  <Table
                    columns={paramColumns}
                    dataSource={paramData}
                    pagination={false}
                    size="small"
                  />
                </Card>
              </Col>
              <Col xs={24} lg={12}>
                <Card title="性能指标">
                  <Space direction="vertical" style={{ width: '100%' }}>
                    <div>
                      <Text>复杂度评分</Text>
                      <Progress 
                        percent={(metrics.complexity_score * 100)} 
                        status={metrics.complexity_score > 0.8 ? 'success' : 'normal'}
                      />
                    </div>
                    <div>
                      <Text>效率评分</Text>
                      <Progress 
                        percent={(metrics.efficiency_score * 100)} 
                        status={metrics.efficiency_score > 0.8 ? 'success' : 'normal'}
                      />
                    </div>
                    <div style={{ marginTop: 16 }}>
                      <Text type="secondary">优化耗时: {result.optimization_time?.toFixed(2)}秒</Text>
                    </div>
                    <div>
                      <Text type="secondary">总评估次数: {result.total_evaluated || result.iterations || 0}</Text>
                    </div>
                  </Space>
                </Card>
              </Col>
            </Row>
          </TabPane>

          <TabPane tab="详细报告" key="4">
            <Card title="优化分析报告">
              <pre style={{ 
                whiteSpace: 'pre-wrap', 
                fontFamily: 'monospace', 
                background: '#f5f5f5', 
                padding: '16px',
                borderRadius: '4px',
                fontSize: '12px',
                lineHeight: '1.6'
              }}>
                {report}
              </pre>
            </Card>
          </TabPane>
        </Tabs>

        {/* 操作按钮 */}
        <div style={{ textAlign: 'center', marginTop: 32 }}>
          <Space size="large">
            <Button
              size="large"
              icon={<ReloadOutlined />}
              onClick={() => navigate('/optimize')}
            >
              重新优化
            </Button>
            <Button
              type="primary"
              size="large"
              icon={<DownloadOutlined />}
              loading={isExporting}
              disabled={!activeLayout || isWritingToCad}
              onClick={handleExportDxf}
            >
              导出 DXF
            </Button>
            <Button
              type="primary"
              ghost
              size="large"
              icon={<UploadOutlined />}
              loading={isWritingToCad}
              disabled={!activeLayout || isExporting}
              onClick={handleDrawInAutoCAD}
            >
              回写到 AutoCAD
            </Button>
          </Space>
        </div>
      </div>
    </div>
  );
};

export default ResultPage;
