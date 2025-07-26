import React from 'react';
import { Layout as AntLayout, Menu, Typography } from 'antd';
import { useNavigate, useLocation } from 'react-router-dom';
import { HomeOutlined, SettingOutlined, BarChartOutlined, HistoryOutlined } from '@ant-design/icons';

const { Header, Content, Footer } = AntLayout;
const { Title } = Typography;

interface LayoutProps {
  children: React.ReactNode;
}

const Layout: React.FC<LayoutProps> = ({ children }) => {
  const navigate = useNavigate();
  const location = useLocation();

  const menuItems = [
    {
      key: '/',
      icon: <HomeOutlined />,
      label: '首页',
    },
    {
      key: '/optimize',
      icon: <SettingOutlined />,
      label: '优化设计',
    },
    {
      key: '/result',
      icon: <BarChartOutlined />,
      label: '结果分析',
    },
    {
      key: '/history',
      icon: <HistoryOutlined />,
      label: '历史记录',
    },
  ];

  const handleMenuClick = (e: { key: string }) => {
    navigate(e.key);
  };

  return (
    <AntLayout className="app">
      <Header className="layout-header">
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <Title level={3} style={{ margin: 0, color: '#1890ff' }}>
            砖块铺装优化系统
          </Title>
          <Menu
            theme="light"
            mode="horizontal"
            selectedKeys={[location.pathname]}
            items={menuItems}
            onClick={handleMenuClick}
            style={{ border: 'none', background: 'transparent' }}
          />
        </div>
      </Header>
      <Content className="layout-content">
        {children}
      </Content>
      <Footer className="layout-footer">
        砖块铺装优化系统 ©2024 Created by Windsurf AI
      </Footer>
    </AntLayout>
  );
};

export default Layout;
