import React, { useState } from 'react';
import { Modal, Button, Radio, Space, Spin, Progress, Alert, Card, Row, Col, Typography } from 'antd';
import { CheckCircleOutlined, CloseCircleOutlined, WarningOutlined } from '@ant-design/icons';

interface SystemTestModalProps {
  visible: boolean;
  onClose: () => void;
}

const SystemTestModal: React.FC<SystemTestModalProps> = ({ visible, onClose }) => {
  const [runFullPytest, setRunFullPytest] = useState(false);
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<any>(null);
  const [progress, setProgress] = useState(0);

  const handleRunBenchmark = async () => {
    setLoading(true);
    setProgress(0);
    setResults(null);

    const progressInterval = setInterval(() => {
      setProgress(prev => Math.min(prev + (runFullPytest ? 5 : 10), 90));
    }, runFullPytest ? 1000 : 500);

    try {
      const response = await fetch('/api/benchmark', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          quick_mode: !runFullPytest,
          skip_stress: true,
          run_pytest: runFullPytest
        }),
      });

      const responseText = await response.text();
      clearInterval(progressInterval);
      setProgress(100);

      try {
        const data = JSON.parse(responseText);
        setResults(data);
      } catch (e) {
        throw new Error(responseText);
      }
    } catch (error) {
      clearInterval(progressInterval);
      setProgress(100);
      console.error('Benchmark test failed:', error);
      setResults({
        success: false,
        error: 'Backend returned an invalid response or a network error occurred',
        rawResponse: error instanceof Error ? error.message : String(error),
      });
    } finally {
      setLoading(false);
    }
  };

  const showConfirmAndRun = () => {
    Modal.confirm({
      title: 'System Test Options',
      content: (
        <div>
          <p>Please select a test mode:</p>
          <Radio.Group defaultValue={false} onChange={(e) => setRunFullPytest(e.target.value)}>
            <Space direction="vertical">
              <Radio value={false}>Standard Test (Health Check + Simple Algorithm Test)</Radio>
              <Radio value={true}>Full Test (Run all pytest unit tests)</Radio>
            </Space>
          </Radio.Group>
          <div style={{ marginTop: 16, color: '#ff4d4f' }}>
            Note: The full test may take a long time. Please be patient.
          </div>
        </div>
      ),
      onOk: handleRunBenchmark,
      okText: 'Start Test',
      cancelText: 'Cancel',
    });
  };
  
  const handleClose = () => {
    setResults(null);
    setProgress(0);
    onClose();
  };

  const renderResults = () => {
    if (!results) {
        // Initial view before running the test
        return (
            <div style={{ textAlign: 'center', padding: '40px 0' }}>
                <Typography.Title level={4}>System Test Panel</Typography.Title>
                <Typography.Paragraph>
                    Run a series of tests to check system health, dependencies, and performance.
                </Typography.Paragraph>
                <Button type="primary" size="large" onClick={showConfirmAndRun}>
                    Run System Test
                </Button>
            </div>
        );
    }
    
    if (loading) {
        return (
            <div style={{ textAlign: 'center', padding: '40px 0' }}>
              <Spin size="large" />
              <div style={{ marginTop: 16 }}>Running system tests...</div>
              <Progress percent={progress} status="active" style={{ marginTop: 16 }} />
            </div>
        );
    }

    if (!results.success) {
      return (
        <Alert
          message="Test Failed"
          description={
            <pre style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-all' }}>
              {JSON.stringify(results, null, 2)}
            </pre>
          }
          type="error"
          showIcon
          icon={<CloseCircleOutlined />}
        />
      );
    }

    const { data } = results;
    const { health, algorithm } = data;
    const testItems: any[] = [];

    if (health?.dependencies) {
      Object.entries(health.dependencies).forEach(([lib, status]) => {
        testItems.push({
          name: `Dependency Check - ${lib}`,
          description: `Check if ${lib} library is correctly installed and available`,
          status: status === 'OK' ? 'success' : 'error',
          result: status === 'OK' ? '✓ Available' : '✗ Missing or Exception'
        });
      });
    }

    if (health?.modules) {
      Object.entries(health.modules).forEach(([module, status]) => {
        testItems.push({
          name: `Core Module Check - ${module}`,
          description: `Verify that core modules can be imported and used normally`,
          status: status === 'OK' ? 'success' : 'error',
          result: status === 'OK' ? '✓ Normal' : `✗ ${status}`
        });
      });
    }
    
    const isPytestResults = algorithm?.test_cases && algorithm.test_cases.length > 0 && algorithm.test_cases[0].module !== undefined;

    if (isPytestResults) {
      const moduleTests: Record<string, any[]> = {};
      algorithm.test_cases.forEach((testCase: any) => {
        const moduleName = testCase.module || 'Unknown Module';
        if (!moduleTests[moduleName]) {
          moduleTests[moduleName] = [];
        }
        moduleTests[moduleName].push(testCase);
      });

      Object.entries(moduleTests).forEach(([moduleName, tests]) => {
        const totalTests = tests.length;
        const passedTests = tests.filter(t => t.success).length;
        const passRate = totalTests > 0 ? (passedTests / totalTests) : 0;
        
        testItems.push({
          name: `Module Test - ${moduleName}`,
          description: `Unit test results for the ${moduleName} module`,
          status: passRate === 1 ? 'success' : passRate >= 0.8 ? 'warning' : 'error',
          result: `${passedTests}/${totalTests} tests passed (${(passRate * 100).toFixed(1)}%)`
        });
      });
    } else if (algorithm?.test_cases?.length > 0) {
        algorithm.test_cases.forEach((testCase: any) => {
            testItems.push({
              name: `Algorithm Performance Test - ${testCase.name}`,
              description: 'Run the actual tile layout optimization algorithm to verify core functionality.',
              status: testCase.success ? 'success' : 'error',
              result: testCase.success 
                ? `✓ Execution successful (${testCase.execution_time?.toFixed(2)}s)` 
                : '✗ Execution failed'
            });
        });
    }

    return (
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <Alert
          message={`System Status: ${data?.summary?.overall_status || 'UNKNOWN'}`}
          description={data?.summary?.issues?.length > 0 ? data.summary.issues.join(', ') : 'System is running normally'}
          type={data?.summary?.overall_status === 'PASS' ? 'success' : data?.summary?.overall_status === 'PARTIAL' ? 'warning' : 'error'}
          showIcon
          icon={data?.summary?.overall_status === 'PASS' ? <CheckCircleOutlined /> : 
                data?.summary?.overall_status === 'PARTIAL' ? <WarningOutlined /> : <CloseCircleOutlined />}
        />
        
        <Card size="small" title={`Test Item Details (Total ${testItems.length} items)`}>
          <Space direction="vertical" style={{ width: '100%' }} size="small">
            {testItems.map((item, index) => (
              <div key={index} style={{ 
                padding: '8px 12px', 
                border: '1px solid #f0f0f0', 
                borderRadius: '4px',
                backgroundColor: item.status === 'success' ? '#f6ffed' : 
                               item.status === 'error' ? '#fff2f0' : '#f0f9ff'
              }}>
                <div style={{ 
                  fontWeight: 'bold', 
                  color: item.status === 'success' ? '#52c41a' : 
                         item.status === 'error' ? '#ff4d4f' : '#1890ff',
                  marginBottom: '4px'
                }}>
                  {item.name}
                </div>
                <div style={{ fontSize: '12px', color: '#666', marginBottom: '4px' }}>
                  {item.description}
                </div>
                <div style={{ 
                  fontSize: '13px',
                  color: item.status === 'success' ? '#52c41a' : 
                         item.status === 'error' ? '#ff4d4f' : '#1890ff'
                }}>
                  {item.result}
                </div>
              </div>
            ))}
          </Space>
        </Card>
        
        {algorithm?.summary && (
          <Card size="small" title="Performance Statistics">
            <Row gutter={16}>
              <Col span={8}>
                <div>Test Pass Rate: {(algorithm.summary.success_rate * 100).toFixed(1)}%</div>
              </Col>
              <Col span={8}>
                <div>Avg Execution Time: {algorithm.summary.avg_execution_time?.toFixed(2)}s</div>
              </Col>
              <Col span={8}>
                <div>Test Cases: {algorithm.summary.successful_tests}/{algorithm.summary.total_tests}</div>
              </Col>
            </Row>
          </Card>
        )}
        
        <div style={{ fontSize: '12px', color: '#666' }}>
          Test Time: {data.timestamp ? new Date(data.timestamp).toLocaleString() : 'Unknown'}
        </div>
      </Space>
    );
  };

  return (
    <Modal
      title="System Test"
      open={visible}
      onCancel={handleClose}
      footer={[
        <Button key="rerun" onClick={showConfirmAndRun} disabled={loading}>
          Re-run Test
        </Button>,
        <Button key="close" onClick={handleClose}>
          Close
        </Button>
      ]}
      width={800}
    >
      {renderResults()}
    </Modal>
  );
};

export default SystemTestModal;