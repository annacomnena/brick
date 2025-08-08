import React, { useState, useRef, useEffect } from 'react';
import { Card, Row, Col, Form, Select, Button, message, Progress, Typography, Space, Divider, InputNumber, Modal, Input, Tag } from 'antd';
import { Stage, Layer, Line, Circle } from 'react-konva';
import { PlayCircleOutlined, ClearOutlined, StopOutlined, SaveOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { startOptimization, getOptimizationStatus, getOptimizationResult, stopOptimization, getPresets, saveTilePreset } from '../services/api';
import { useOptimizationStore } from '../stores/optimizationStore';
import HelpTooltip from '../components/HelpTooltip';
import { optimizePageHelp } from '../config/helpContent';
import { calculatePolygonArea, calculatePolygonPerimeter } from '../utils/geometry';

const { Title, Text } = Typography;
const { Option } = Select;

interface Point {
  x: number;
  y: number;
}

const OptimizePage: React.FC = () => {
  const navigate = useNavigate();
  const [form] = Form.useForm();
  const stageRef = useRef<any>(null);
  const canvasContainerRef = useRef<HTMLDivElement>(null);
  
  const [polygon, setPolygon] = useState<Point[]>([]);
  const [isOptimizing, setIsOptimizing] = useState(false);
  const [progress, setProgress] = useState(0);
  const [optimizationMessage, setOptimizationMessage] = useState('');
  const [currentTaskId, setCurrentTaskId] = useState<string | null>(null);
  const [polygonArea, setPolygonArea] = useState<number>(0);
  const [polygonPerimeter, setPolygonPerimeter] = useState<number>(0);
  const PIXELS_PER_METER = 60;
  const [canvasSize, setCanvasSize] = useState({ width: 800, height: 500 });
  const [transform, setTransform] = useState({ scale: 1, x: 0, y: 0 });
  const pollingInterval = useRef<number | null>(null);
  
  // 优化模式和自定义参数状态
  const [optimizationMode, setOptimizationMode] = useState<'preset' | 'custom'>('preset');
  const [customParams, setCustomParams] = useState({
    angle_steps: 18,
    offset_x_steps: 5,
    offset_y_steps: 5,
    gap_steps: 3
  });
  
  const { setResult, polygon: storePolygon, setTaskId, bulgePolyline, selectedEngine, previewTessPreset, geometryEngine, fetchGeometryEngine, dataAcqMode } = useOptimizationStore();
  
  // --- 新增状态，用于存储从API获取的预设 ---
  const [tilePresets, setTilePresets] = useState<any>({});
  
  // --- 新增状态，用于保存自定义预设 ---
  const [isModalVisible, setIsModalVisible] = useState(false);
  const [newPresetName, setNewPresetName] = useState('');
  
  // 离散化质量预设映射（读取自全局store的preset键）
  const tessellationPresets: Record<string, { max_angle_deg: number; max_length: number }> = {
    draft: { max_angle_deg: 3.0, max_length: 10.0 },
    normal: { max_angle_deg: 1.0, max_length: 2.0 },
    high: { max_angle_deg: 0.5, max_length: 1.0 },
    ultra: { max_angle_deg: 0.1, max_length: 0.2 },
  };

  // 动态设置画布尺寸
  useEffect(() => {
    const updateSize = () => {
      if (canvasContainerRef.current) {
        const padding = 32; 
        setCanvasSize({
          width: canvasContainerRef.current.offsetWidth - padding,
          height: 500,
        });
      }
    };
    updateSize();
    window.addEventListener('resize', updateSize);
    return () => window.removeEventListener('resize', updateSize);
  }, []);

  // 当多边形或画布尺寸变化时，计算变换
  useEffect(() => {
    if (polygon.length === 0) {
      setPolygonArea(0);
      setPolygonPerimeter(0);
      return;
    };

    // 先将像素坐标转换为米，再进行计算
    const polygonInMeters = polygon.map(p => ({ x: p.x / PIXELS_PER_METER, y: p.y / PIXELS_PER_METER }));
    const area = calculatePolygonArea(polygonInMeters);
    const perimeter = calculatePolygonPerimeter(polygonInMeters);
    setPolygonArea(area);
    setPolygonPerimeter(perimeter);

    // 计算缩放和偏移以适应画布
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    for (const p of polygon) {
      minX = Math.min(minX, p.x);
      minY = Math.min(minY, p.y);
      maxX = Math.max(maxX, p.x);
      maxY = Math.max(maxY, p.y);
    }
    const bbox = {
      minX, minY, maxX, maxY,
      width: maxX - minX,
      height: maxY - minY,
    };

    if (bbox.width === 0 || bbox.height === 0) {
      setTransform({
        scale: 1,
        x: canvasSize.width / 2 - bbox.minX,
        y: canvasSize.height / 2 + bbox.minY,
      });
      return;
    }

    const padding = 50;
    const scaleX = (canvasSize.width - padding * 2) / bbox.width;
    const scaleY = (canvasSize.height - padding * 2) / bbox.height;
    const scale = Math.min(scaleX, scaleY);

    const offsetX = (canvasSize.width - bbox.width * scale) / 2 - bbox.minX * scale;
    const offsetY = (canvasSize.height - bbox.height * scale) / 2 - bbox.minY * scale;

    setTransform({ scale, x: offsetX, y: offsetY });
  }, [polygon, canvasSize]);

  // --- 新增逻辑：页面加载时获取所有预设 ---
  const fetchPresets = async () => {
    try {
      const response = await getPresets();
      if (response.success) {
        setTilePresets(response.data.tiles);
      } else {
        console.error('获取预设失败:', response.error);
      }
    } catch (error) {
      console.error('获取预设时发生错误:', error);
    }
  };

  useEffect(() => {
    fetchPresets();
  }, []);

  // 若用户直接进入本页，确保全局引擎信息已加载
  useEffect(() => {
    if (!geometryEngine) {
      fetchGeometryEngine();
    }
  }, [geometryEngine, fetchGeometryEngine]);

  // 页面加载时自动加载store中的多边形数据
  useEffect(() => {
    if (storePolygon && storePolygon.length > 0) {
      // 从CAD获取的数据是米，需要转换为像素以在画布上显示
      const convertedPolygon = storePolygon.map(([x, y]) => ({
        x: x * PIXELS_PER_METER,
        y: canvasSize.height - (y * PIXELS_PER_METER) // Convert Y-up meters to Y-down pixels
      }));
      setPolygon(convertedPolygon);
      
      message.success({
        content: `已自动加载从AutoCAD获取的多边形区域（${storePolygon.length}个顶点）`,
        duration: 3,
      });
    }
  }, [storePolygon]);

  // --- 新增逻辑：保存自定义预设 ---
  const showSavePresetModal = () => {
    const { tile_width, tile_height } = form.getFieldsValue();
    if (!tile_width || !tile_height) {
      message.warning('请输入有效的砖块宽度和高度');
      return;
    }
    setIsModalVisible(true);
  };

  const handleSavePreset = async () => {
    if (!newPresetName.trim()) {
      message.warning('预设名称不能为空');
      return;
    }
    const { tile_width, tile_height } = form.getFieldsValue();
    try {
      const result = await saveTilePreset({
        name: newPresetName,
        width: tile_width,
        height: tile_height,
      });
      if (result.success) {
        message.success('预设保存成功！');
        setIsModalVisible(false);
        setNewPresetName('');
        await fetchPresets(); // 重新获取预设列表
      } else {
        message.error(`保存失败: ${result.error}`);
      }
    } catch (error) {
      message.error('保存预设时发生网络错误');
    }
  };

  // 预设选项
  const optimizeMethods = [
    { value: 'grid', label: '网格搜索' },
    { value: 'random', label: '随机搜索' },
    { value: 'genetic', label: '遗传算法' },
  ];

  // 清除加载的多边形
  const clearDrawing = () => {
    setPolygon([]);
  };

  // 执行优化
  const handleOptimize = async (values: any) => {
    if (polygon.length < 3) {
      message.error('请先从AutoCAD加载一个多边形区域');
      return;
    }


    setIsOptimizing(true);
    setProgress(0);
    setOptimizationMessage('正在启动优化任务...');

    try {
      // 将画布的像素坐标转换为米，再发送给后端
      // 关键修复：翻转Y轴以匹配后端笛卡尔坐标系
      const polygonInMeters = polygon.map(p => [
        p.x / PIXELS_PER_METER, 
        (canvasSize.height - p.y) / PIXELS_PER_METER
      ]);
      
      console.log('--- Sending to Backend (Y-Flipped) ---');
      console.log('Polygon in meters:', JSON.stringify(polygonInMeters));
      console.log('Full request data:', values);

      const requestData: any = {
        polygon: polygonInMeters,
        ...values,
        max_iterations: values.method === 'genetic' ? 50 : 100,
      };

      // 显式设置几何引擎
      if (selectedEngine) {
        requestData.clip_engine = selectedEngine;
        console.log(`[Frontend] Set clip_engine: ${selectedEngine}`);
      }
      
      // 提供延迟离散化配置（供 pyclipper/shapely 使用；OCC 将直接使用弧段）
      const tess = tessellationPresets[previewTessPreset] || tessellationPresets.normal;
      requestData.tessellation = tess;
      console.log('[Frontend] Tessellation config:', tess);

      // 根据全局数据获取模式，决定优化输入的几何类型
      if (
        dataAcqMode === 'bulge' &&
        bulgePolyline &&
        bulgePolyline.vertices &&
        bulgePolyline.vertices.length > 0
      ) {
        requestData.geometry_input = 'bulge';
        requestData.polyline = bulgePolyline;
        console.log('[Frontend] geometry_input=bulge, vertices:', bulgePolyline.vertices.length);
      } else {
        requestData.geometry_input = 'polygon';
        // 显式移除 polyline 以保持契约清晰
        if (requestData.polyline) delete requestData.polyline;
        console.log('[Frontend] geometry_input=polygon');
      }
      
      // 添加优化等级预设或自定义参数
      if (values.optimization_preset === 'custom') {
        requestData.optimization_preset = 'custom';
        requestData.custom_params = customParams;
        console.log('Using custom optimization parameters:', customParams);
      } else {
        requestData.optimization_preset = values.optimization_preset || '标准';
        console.log('Using preset optimization level:', requestData.optimization_preset);
      }

      // 1. 启动优化任务
      const startResult = await startOptimization(requestData);
      if (!startResult.success || !startResult.task_id) {
        throw new Error(startResult.error || '启动优化任务失败');
      }
      const taskId = startResult.task_id;
      setCurrentTaskId(taskId);
      setTaskId(taskId); // <-- 关键修改：将taskId存入全局store
      setOptimizationMessage('任务已启动，正在获取进度...');

      // 2. 轮询任务状态
      pollingInterval.current = window.setInterval(async () => {
        try {
          const statusResult = await getOptimizationStatus(taskId);
          if (statusResult.success && statusResult.task) {
            const task = statusResult.task;
            setProgress(task.progress);
            setOptimizationMessage(task.message || `当前最佳评分: ${task.current_best_score.toFixed(3)}`);

            if (task.status === 'completed') {
              if (pollingInterval.current) clearInterval(pollingInterval.current);
              setCurrentTaskId(null);
              setProgress(100);
              setOptimizationMessage('优化完成，正在获取结果...');

              // 3. 获取最终结果
              const finalResult = await getOptimizationResult(taskId);
              if (finalResult.success && finalResult.data) {
                setResult(finalResult.data);
                message.success('优化成功！');
                setTimeout(() => navigate('/result'), 500);
              } else {
                throw new Error(finalResult.error || '获取最终结果失败');
              }
            } else if (task.status === 'failed' || task.status === 'cancelled') {
              if (pollingInterval.current) clearInterval(pollingInterval.current);
              setCurrentTaskId(null);
              const finalMessage = task.status === 'failed' ? (task.error || '后台任务执行失败') : '任务已被取消';
              throw new Error(finalMessage);
            }
          }
        } catch (pollError) {
          if (pollingInterval.current) clearInterval(pollingInterval.current);
          setCurrentTaskId(null);
          message.error('轮询进度失败，请检查网络连接');
          setIsOptimizing(false);
        }
      }, 2000); // 每2秒轮询一次

    } catch (error: any) {
      if (pollingInterval.current) clearInterval(pollingInterval.current);
      message.error(`操作失败: ${error.message || '未知错误'}`);
      setIsOptimizing(false);
      setProgress(0);
      setOptimizationMessage('');
      setCurrentTaskId(null);
    }
  };

  const handleStopOptimize = async () => {
    if (!currentTaskId) {
      message.warning('没有正在运行的任务可停止');
      return;
    }

    try {
      const result = await stopOptimization(currentTaskId);
      if (result.success) {
        message.info('已发送停止请求，任务将很快终止。');
        // 轮询逻辑将处理后续状态更新
      } else {
        throw new Error(result.error || '发送停止请求失败');
      }
    } catch (error: any) {
      message.error(`停止任务失败: ${error.message || '未知错误'}`);
    }
  };

  // 绘制多边形路径
  const getPolygonPath = () => {
    if (polygon.length < 2) return [];
    
    const points: number[] = [];
    polygon.forEach(point => {
      points.push(point.x, point.y);
    });
    
    // 如果多边形有效，则闭合路径
    if (polygon.length >= 3) {
      points.push(polygon[0].x, polygon[0].y);
    }
    
    return points;
  };

  return (
    <div className="page-container fade-in">
      <div className="page-header">
        <Title level={2} className="page-title" style={{ color: 'white', margin: 0 }}>
          优化设计
        </Title>
        <Text className="page-description" style={{ color: 'rgba(255,255,255,0.9)' }}>
          显示从AutoCAD加载的铺装区域并设置优化参数
        </Text>
      </div>

      <div className="page-content">
        <Row gutter={[24, 24]}>
          {/* 绘图区域 */}
          <Col xs={24} lg={16}>
            <Card title="铺装区域预览" className="canvas-container">
              <div className="canvas-toolbar">
                <Space>
                  <Button 
                    icon={<ClearOutlined />}
                    onClick={clearDrawing}
                    disabled={isOptimizing || polygon.length === 0}
                  >
                    清除图形
                  </Button>
                  <Divider type="vertical" />
                  <Text type="secondary">
                    {polygon.length > 0 
                      ? `顶点数: ${polygon.length} | 面积: ${polygonArea.toFixed(2)} m² | 周长: ${polygonPerimeter.toFixed(2)} m`
                      : '请从首页通过AutoCAD加载一个几何图形'
                    }
                  </Text>
                </Space>
              </div>
              
              <div className="canvas-content" ref={canvasContainerRef} style={{ width: '100%', height: '500px' }}>
                <Stage
                  ref={stageRef}
                  width={canvasSize.width}
                  height={canvasSize.height}
                  style={{ border: '1px solid #e8e8e8', cursor: 'default' }}
                >
                  <Layer
                    scaleX={transform.scale}
                    scaleY={transform.scale} // Removed negative scale, as polygon state now holds Y-down pixels
                    x={transform.x}
                    y={transform.y}
                  >
                    {/* 绘制多边形 */}
                    {polygon.length > 1 && (
                      <Line
                        points={getPolygonPath()}
                        stroke="#1890ff"
                        strokeWidth={2 / transform.scale}
                        fill={polygon.length >= 3 ? 'rgba(24, 144, 255, 0.1)' : undefined}
                        closed={polygon.length >= 3}
                      />
                    )}
                    
                    {/* 绘制顶点 */}
                    {polygon.map((point, index) => (
                      <Circle
                        key={index}
                        x={point.x}
                        y={point.y}
                        radius={4 / transform.scale}
                        fill="#1890ff"
                        stroke="#fff"
                        strokeWidth={1.5 / transform.scale}
                      />
                    ))}
                  </Layer>
                </Stage>
              </div>
            </Card>
          </Col>

          {/* 参数设置 */}
          <Col xs={24} lg={8}>
            {/* 全局只读设置展示 */}
            <Card title="全局设置" size="small" style={{ marginBottom: 8 }}>
              <Space direction="vertical">
                <div>
                  <Text type="secondary">几何引擎:</Text>{' '}
                  <Tag color="blue">{selectedEngine || '未选择'}</Tag>
                  {geometryEngine && selectedEngine ? (
                    <Text type="secondary" style={{ marginLeft: 8 }}>
                      {geometryEngine.engine_descriptions?.[selectedEngine] || ''}
                    </Text>
                  ) : null}
                </div>
                <div>
                  <Text type="secondary">离散化质量:</Text>{' '}
                  <Tag>{previewTessPreset}</Tag>
                  <Text type="secondary" style={{ marginLeft: 8 }}>
                    {(() => {
                      const t = tessellationPresets[previewTessPreset] || tessellationPresets.normal;
                      return `${t.max_angle_deg}° / ${t.max_length}m`;
                    })()}
                  </Text>
                </div>
              </Space>
            </Card>
            
            <Card title="优化参数" style={{ marginBottom: 16 }}>
              <Form
                form={form}
                layout="vertical"
                onFinish={handleOptimize}
                initialValues={{
                  method: 'grid',
                  optimization_preset: 'standard',
                  weights_preset: 'balance',
                  gap: 1.0, // 默认砖缝
                }}
              >
                {/* 砖块规格设置 */}
                <Form.Item
                  label="砖块规格预设"
                  name="tile_preset"
                >
                  <Select
                    placeholder="选择或手动输入规格"
                    onChange={(value) => {
                      const preset = tilePresets[value];
                      if (preset) {
                        form.setFieldsValue({
                          tile_width: preset.width,
                          tile_height: preset.height,
                        });
                      }
                    }}
                  >
                    {Object.entries(tilePresets).map(([key, value]: [string, any]) => (
                      <Option key={key} value={key}>
                        {value.name}
                      </Option>
                    ))}
                  </Select>
                </Form.Item>

                <Form.Item
                  label="砖块宽度 (cm)"
                  name="tile_width"
                  rules={[{ required: true, message: '请输入砖块宽度' }]}
                >
                  <InputNumber style={{ width: '100%' }} />
                </Form.Item>
                
                <Row align="middle" gutter={8}>
                  <Col flex="auto">
                    <Form.Item
                      label="砖块高度 (cm)"
                      name="tile_height"
                      rules={[{ required: true, message: '请输入砖块高度' }]}
                    >
                      <InputNumber style={{ width: '100%' }} />
                    </Form.Item>
                  </Col>
                  <Col>
                    <Button 
                      icon={<SaveOutlined />} 
                      onClick={showSavePresetModal}
                      style={{ marginTop: '8px' }}
                    >
                      保存
                    </Button>
                  </Col>
                </Row>

                <Form.Item label="砖缝模式">
                  <Select
                    defaultValue="fixed"
                    onChange={() => {
                      // 在这里添加处理模式切换的逻辑
                    }}
                  >
                    <Option value="fixed">固定值</Option>
                    <Option value="range">范围优化</Option>
                  </Select>
                </Form.Item>

                <Form.Item
                  noStyle
                  shouldUpdate={(prevValues, currentValues) => prevValues.gap_mode !== currentValues.gap_mode}
                >
                  {({ getFieldValue }) =>
                    getFieldValue('gap_mode') === 'range' ? (
                      <Row gutter={8}>
                        <Col span={12}>
                          <Form.Item
                            label="最小砖缝 (cm)"
                            name="gap_min"
                            rules={[{ required: true, message: '请输入最小砖缝' }]}
                          >
                            <InputNumber style={{ width: '100%' }} step={0.1} />
                          </Form.Item>
                        </Col>
                        <Col span={12}>
                          <Form.Item
                            label="最大砖缝 (cm)"
                            name="gap_max"
                            rules={[{ required: true, message: '请输入最大砖缝' }]}
                          >
                            <InputNumber style={{ width: '100%' }} step={0.1} />
                          </Form.Item>
                        </Col>
                      </Row>
                    ) : (
                      <Form.Item
                        label="砖缝 (cm)"
                        name="gap"
                        rules={[{ required: true, message: '请输入砖缝大小' }]}
                      >
                        <InputNumber style={{ width: '100%' }} step={0.1} />
                      </Form.Item>
                    )
                  }
                </Form.Item>

                <Form.Item
                  label={
                    <span>
                      优化算法
                      <HelpTooltip
                        title={optimizePageHelp.optimizeMethod.title}
                        content={optimizePageHelp.optimizeMethod.content}
                        placement="right"
                      />
                    </span>
                  }
                  name="method"
                  rules={[{ required: true, message: '请选择优化算法' }]}
                >
                  <Select placeholder="选择优化算法">
                    {optimizeMethods.map(method => (
                      <Option key={method.value} value={method.value}>
                        {method.label}
                      </Option>
                    ))}
                  </Select>
                </Form.Item>

                <Form.Item
                  label="优化等级"
                  name="optimization_preset"
                  rules={[{ required: true, message: '请选择优化等级' }]}
                  initialValue="标准"
                >
                  <Select 
                    placeholder="选择优化等级"
                    onChange={(value) => {
                      setOptimizationMode(value === 'custom' ? 'custom' : 'preset');
                    }}
                  >
                    <Option value="快速">快速 - 较少迭代，快速得出结果</Option>
                    <Option value="标准">标准 - 平衡速度和质量</Option>
                    <Option value="精细">精细 - 更多迭代，更好的结果</Option>
                    <Option value="极致">极致 - 最高质量，耗时最长</Option>
                    <Option value="custom">自定义 - 手动设置参数</Option>
                  </Select>
                </Form.Item>

                {optimizationMode === 'custom' && (
                  <>
                    <Divider orientation="left" style={{ margin: '16px 0 8px 0' }}>
                      <Text type="secondary" style={{ fontSize: '12px' }}>自定义参数</Text>
                    </Divider>
                    
                    <Row gutter={16}>
                      <Col span={12}>
                        <Form.Item label="角度步数">
                          <InputNumber
                            min={1}
                            max={36}
                            value={customParams.angle_steps}
                            onChange={(value) => setCustomParams(prev => ({ ...prev, angle_steps: value || 18 }))}
                            style={{ width: '100%' }}
                            placeholder="18"
                          />
                        </Form.Item>
                      </Col>
                      <Col span={12}>
                        <Form.Item label="间隙步数">
                          <InputNumber
                            min={1}
                            max={10}
                            value={customParams.gap_steps}
                            onChange={(value) => setCustomParams(prev => ({ ...prev, gap_steps: value || 3 }))}
                            style={{ width: '100%' }}
                            placeholder="3"
                          />
                        </Form.Item>
                      </Col>
                    </Row>
                    
                    <Row gutter={16}>
                      <Col span={12}>
                        <Form.Item label="X偏移步数">
                          <InputNumber
                            min={1}
                            max={20}
                            value={customParams.offset_x_steps}
                            onChange={(value) => setCustomParams(prev => ({ ...prev, offset_x_steps: value || 5 }))}
                            style={{ width: '100%' }}
                            placeholder="5"
                          />
                        </Form.Item>
                      </Col>
                      <Col span={12}>
                        <Form.Item label="Y偏移步数">
                          <InputNumber
                            min={1}
                            max={20}
                            value={customParams.offset_y_steps}
                            onChange={(value) => setCustomParams(prev => ({ ...prev, offset_y_steps: value || 5 }))}
                            style={{ width: '100%' }}
                            placeholder="5"
                          />
                        </Form.Item>
                      </Col>
                    </Row>
                    
                    <Text type="secondary" style={{ fontSize: '12px', display: 'block', marginBottom: '16px' }}>
                      提示：参数值越大，搜索越精细但耗时越长。总迭代次数 = 角度步数 × X偏移步数 × Y偏移步数 × 间隙步数
                    </Text>
                  </>
                )}

                {isOptimizing && (
                  <div style={{ marginBottom: 16 }}>
                    <Text>优化进度</Text>
                    <Progress percent={Math.round(progress)} status="active" />
                    {optimizationMessage && <Text type="secondary" style={{ marginTop: 8, display: 'block' }}>{optimizationMessage}</Text>}
                  </div>
                )}

                <Form.Item>
                  {!isOptimizing ? (
                    <Button
                      type="primary"
                      htmlType="submit"
                      icon={<PlayCircleOutlined />}
                      loading={isOptimizing}
                      disabled={polygon.length < 3}
                      block
                      size="large"
                    >
                      开始优化
                    </Button>
                  ) : (
                    <Button
                      type="primary"
                      danger
                      icon={<StopOutlined />}
                      onClick={handleStopOptimize}
                      block
                      size="large"
                    >
                      停止优化
                    </Button>
                  )}
                </Form.Item>
              </Form>
            </Card>

            <Modal
              title="保存砖块规格预设"
              visible={isModalVisible}
              onOk={handleSavePreset}
              onCancel={() => setIsModalVisible(false)}
              okText="保存"
              cancelText="取消"
            >
              <Input
                placeholder="请输入新预设的名称"
                value={newPresetName}
                onChange={(e) => setNewPresetName(e.target.value)}
              />
              <Text type="secondary" style={{ marginTop: 8, display: 'block' }}>
                将保存当前输入的砖块宽度和高度。
              </Text>
            </Modal>

            {/* 使用说明 */}
            <Card 
              title="使用说明"
              style={{ marginTop: 16 }}
            >
              <Space direction="vertical" size="small">
                <Text>1. 本页面用于显示从AutoCAD加载的几何图形。</Text>
                <Text>2. 如果当前没有图形，请返回首页。</Text>
                <Text>3. 在首页的AutoCAD控制面板中连接并选择一个封闭的多段线或圆形。</Text>
                <Text>4. 加载成功后，将自动跳转到此页面。</Text>
                <Text>5. 在此设置优化参数，然后点击“开始优化”。</Text>
              </Space>
            </Card>
          </Col>
        </Row>
      </div>
    </div>
  );
};

export default OptimizePage;
