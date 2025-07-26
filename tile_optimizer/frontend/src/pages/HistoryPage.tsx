import React, { useState, useEffect } from 'react';
import { Table, Button, Tag, Popconfirm, message, Typography, Space, Card } from 'antd';
import { useNavigate } from 'react-router-dom';
import { DeleteOutlined, EyeOutlined, ReloadOutlined } from '@ant-design/icons';
import { getTasks, deleteTask, TaskInfo } from '../services/api';
import { useOptimizationStore } from '../stores/optimizationStore';

const { Title, Text } = Typography;

const HistoryPage: React.FC = () => {
  const navigate = useNavigate();
  const [tasks, setTasks] = useState<TaskInfo[]>([]);
  const [loading, setLoading] = useState(false);
  const { setTaskId } = useOptimizationStore();

  // 获取任务列表
  const fetchTasks = async () => {
    setLoading(true);
    try {
      const result = await getTasks();
      if (result.success) {
        setTasks(result.tasks);
      } else {
        message.error(result.error || '获取任务列表失败');
      }
    } catch (error) {
      console.error('获取任务列表失败:', error);
      message.error('获取任务列表失败');
    } finally {
      setLoading(false);
    }
  };

  // 删除任务
  const handleDeleteTask = async (taskId: string) => {
    try {
      const result = await deleteTask(taskId);
      if (result.success) {
        message.success(result.message || '任务删除成功');
        // 重新获取任务列表
        fetchTasks();
      } else {
        message.error(result.error || '删除任务失败');
      }
    } catch (error) {
      console.error('删除任务失败:', error);
      message.error('删除任务失败');
    }
  };

  // 查看结果
  const handleViewResult = (taskId: string) => {
    // 将任务ID存入全局状态
    setTaskId(taskId);
    // 跳转到结果页面
    navigate('/result');
  };

  // 页面加载时获取任务列表
  useEffect(() => {
    fetchTasks();
  }, []);

  // 状态标签渲染
  const renderStatusTag = (status: string) => {
    const statusConfig = {
      pending: { color: 'blue', text: '等待中' },
      running: { color: 'processing', text: '运行中' },
      completed: { color: 'success', text: '已完成' },
      failed: { color: 'error', text: '失败' },
      cancelling: { color: 'warning', text: '取消中' },
      cancelled: { color: 'default', text: '已取消' },
    };
    
    const config = statusConfig[status as keyof typeof statusConfig] || { color: 'default', text: status };
    return <Tag color={config.color}>{config.text}</Tag>;
  };

  // 表格列定义
  const columns = [
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 200,
      render: (text: string) => {
        const date = new Date(text);
        return date.toLocaleString('zh-CN', {
          year: 'numeric',
          month: '2-digit',
          day: '2-digit',
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
        });
      },
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 120,
      render: renderStatusTag,
    },
    {
      title: '最佳得分',
      dataIndex: 'best_score',
      key: 'best_score',
      width: 140,
      render: (score: number) => score.toFixed(3),
    },
    {
      title: '结果数量',
      dataIndex: 'result_count',
      key: 'result_count',
      width: 120,
    },
    {
      title: '备注',
      dataIndex: 'message',
      key: 'message',
      width: 300,
      ellipsis: true,
    },
    {
      title: '操作',
      key: 'actions',
      width: 180,
      render: (_: any, record: TaskInfo) => (
        <Space>
          {record.status === 'completed' && (
            <Button
              type="primary"
              size="small"
              icon={<EyeOutlined />}
              onClick={() => handleViewResult(record.id)}
            >
              查看结果
            </Button>
          )}
          <Popconfirm
            title="确认删除"
            description="确定要删除这个任务吗？此操作不可撤销。"
            onConfirm={() => handleDeleteTask(record.id)}
            okText="确定"
            cancelText="取消"
            disabled={record.status === 'running'}
          >
            <Button
              danger
              size="small"
              icon={<DeleteOutlined />}
              disabled={record.status === 'running'}
            >
              删除
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div className="page-container fade-in">
      <div className="page-header">
        <Title level={2} className="page-title" style={{ color: 'white', margin: 0 }}>
          历史优化记录
        </Title>
        <Text className="page-description" style={{ color: 'rgba(255,255,255,0.9)' }}>
          查看和管理历史优化任务记录
        </Text>
      </div>
      
      <div className="page-content">
        <Card>
          <div style={{ marginBottom: '16px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <Button
              type="default"
              icon={<ReloadOutlined />}
              onClick={fetchTasks}
              loading={loading}
            >
              刷新
            </Button>
          </div>
          
          <Table
            columns={columns}
            dataSource={tasks}
            rowKey="id"
            loading={loading}
            pagination={{
              pageSize: 10,
              showSizeChanger: true,
              showQuickJumper: true,
              showTotal: (total, range) => `第 ${range[0]}-${range[1]} 条，共 ${total} 条记录`,
            }}
            scroll={{ x: 1200 }}
          />
        </Card>
      </div>
    </div>
  );
};

export default HistoryPage;
