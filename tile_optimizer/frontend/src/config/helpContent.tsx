import React from 'react';

// 优化页面参数帮助内容配置
export const optimizePageHelp = {
  tilePreset: {
    title: '砖块规格说明',
    content: (
      <div>
        <p><strong>标准砖 (240×115mm)</strong>：传统红砖规格，适用于一般建筑项目</p>
        <p><strong>长条砖 (300×600mm)</strong>：现代流行规格，视觉效果佳，适合大面积铺装</p>
        <p><strong>方砖 (300×300mm)</strong>：经典方形砖，铺装简单，适合各种设计风格</p>
        <p><strong>大板 (600×1200mm)</strong>：大尺寸瓷砖，减少接缝，现代简约风格首选</p>
        <p style={{ marginTop: 8, color: '#666' }}>
          <em>提示：不同规格的砖块会影响材料利用率和施工难度</em>
        </p>
      </div>
    )
  },
  
  weightPreset: {
    title: '优化目标详解',
    content: (
      <div>
        <p><strong>平衡权重</strong>：综合考虑材料利用率、美观度和施工便利性</p>
        <p><strong>节约材料</strong>：优先最大化材料利用率，减少浪费和成本</p>
        <p><strong>美观优先</strong>：注重铺装效果的视觉美观，可能增加材料消耗</p>
        <p><strong>快速施工</strong>：优化铺装方案以减少施工时间和复杂度</p>
        <p style={{ marginTop: 8, color: '#666' }}>
          <em>建议：首次使用选择"平衡权重"，根据具体需求调整</em>
        </p>
      </div>
    )
  },
  
  optimizeMethod: {
    title: '优化算法选择',
    content: (
      <div>
        <p><strong>网格搜索</strong>：系统性搜索最优解，结果稳定但耗时较长</p>
        <p><strong>随机搜索</strong>：快速获得较好解，适合大面积或时间紧迫的项目</p>
        <p><strong>遗传算法</strong>：模拟自然进化，在复杂形状区域表现优异</p>
        <p style={{ marginTop: 8, color: '#666' }}>
          <em>性能对比：网格搜索 &gt; 遗传算法 &gt; 随机搜索（质量）</em><br/>
          <em>速度对比：随机搜索 &gt; 遗传算法 &gt; 网格搜索（速度）</em>
        </p>
      </div>
    )
  },
  
  drawingInstructions: {
    title: '绘制操作指南',
    content: (
      <div>
        <p><strong>手动绘制模式</strong>：</p>
        <ul style={{ paddingLeft: 20, margin: '8px 0' }}>
          <li>点击"开始绘制"进入绘制模式</li>
          <li>在画布上依次点击添加多边形顶点</li>
          <li>右键点击或点击"完成绘制"结束绘制</li>
          <li>多边形需要至少3个顶点才能有效</li>
        </ul>
        <p><strong>AutoCAD导入模式</strong>：</p>
        <ul style={{ paddingLeft: 20, margin: '8px 0' }}>
          <li>从首页点击"从AutoCAD获取选中区域"</li>
          <li>系统会自动加载CAD中选中的多边形</li>
          <li>无需手动绘制，直接进行参数配置</li>
        </ul>
        <p style={{ marginTop: 8, color: '#666' }}>
          <em>提示：AutoCAD导入的精度更高，推荐专业用户使用</em>
        </p>
      </div>
    )
  }
};

// 其他页面的帮助内容可以在这里扩展
export const homePageHelp = {
  autoCADConnection: {
    title: 'AutoCAD连接说明',
    content: (
      <div>
        <p><strong>连接状态</strong>：显示与AutoCAD软件的实时连接状态</p>
        <p><strong>活动文档</strong>：当前AutoCAD中打开的文档名称</p>
        <p><strong>选择集</strong>：AutoCAD中当前选中的对象信息</p>
        <p style={{ marginTop: 8, color: '#666' }}>
          <em>注意：需要先启动AutoCAD软件并打开相关图纸</em>
        </p>
      </div>
    )
  }
};
