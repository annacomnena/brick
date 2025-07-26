import { create } from 'zustand';
import {
  connectToAutoCAD as connectToAutoCADAPI,
  getAutoCADStatus,
  getAutoCADVersions,
  setActiveAutoCADDocument,
  getAutoCADSelection as getAutoCADSelectionAPI,
  AutoCADDocument,
  AutoCADSelectionResult
} from '../services/api';

interface OptimizationResult {
  metrics: {
    composite_score: number;
    waste_ratio: number;
    full_tile_ratio: number;
    coverage_ratio: number;
    complexity_score: number;
    efficiency_score: number;
  };
  parameters: {
    tile_width: number;
    tile_height: number;
    angle: number;
    offset_x: number;
    offset_y: number;
    gap: number;
    clip_engine: string;
  };
  layout: {
    full_tiles: any[];
    cut_tiles: any[];
    total_area: number;
    waste_area: number;
    complexity: number;
    total_tiles: number;
    full_tile_ratio: number;
  };
  report: string;
  optimization_time: number;
  iterations: number;
  total_evaluated: number;
}

interface AutoCADVersion {
  name: string;
  prog_id: string;
}

interface AutoCADStatus {
  connected: boolean;
  status: string;
  message: string;
  document?: any;
  documents?: AutoCADDocument[];
  selection?: any; // 保持可选，以防旧数据
}

interface OptimizationStore {
  result: OptimizationResult | null;
  polygon: number[][];
  taskId: string | null; // 新增：存储当前优化任务的ID
  
  // AutoCAD版本管理
  autocadVersions: AutoCADVersion[];
  selectedProgId: string | null;
  autocadStatus: AutoCADStatus | null;
  isLoadingVersions: boolean;
  isConnecting: boolean;

  // AutoCAD文档和选择管理
  documents: AutoCADDocument[];
  activeDocument: string | null;
  selectionInfo: AutoCADSelectionResult | null; // 新增：存储选择操作的结果
  
  // 智能离散化参数
  maxAngle: number;
  maxLength: number;

  // 原有方法
  setResult: (result: OptimizationResult) => void;
  setPolygon: (polygon: number[][]) => void;
  setTaskId: (taskId: string) => void; // 新增
  clearResult: () => void;
  
  // AutoCAD相关方法
  fetchAutoCADVersions: () => Promise<void>;
  setSelectedProgId: (progId: string) => void;
  connectToAutoCAD: (progId?: string) => Promise<boolean>;
  fetchAutoCADStatus: () => Promise<void>;
  setActiveDocument: (docName: string) => Promise<void>;
  getPolygonFromSelection: () => Promise<void>;
  setMaxAngle: (angle: number) => void;
  setMaxLength: (length: number) => void;
  clearAutoCADData: () => void;
}

export const useOptimizationStore = create<OptimizationStore>((set, get) => ({
  result: null,
  polygon: [],
  taskId: null,
  
  // AutoCAD状态
  autocadVersions: [],
  selectedProgId: 'AutoCAD.Application.22',
  autocadStatus: null,
  isLoadingVersions: false,
  isConnecting: false,

  // 文档和选择状态
  documents: [],
  activeDocument: null,
  selectionInfo: null,
  
  // 智能离散化参数默认值
  maxAngle: 10,
  maxLength: 100,

  // 原有方法
  setResult: (result) => set({ result }),
  setPolygon: (polygon) => set({ polygon }),
  setTaskId: (taskId) => set({ taskId }),
  clearResult: () => set({ result: null, polygon: [], taskId: null }),
  
  // AutoCAD相关方法
  fetchAutoCADVersions: async () => {
    set({ isLoadingVersions: true });
    try {
      const response = await getAutoCADVersions();
      if (response.success) {
        set({
          autocadVersions: response.versions,
          isLoadingVersions: false,
          selectedProgId: get().selectedProgId ||
            (response.versions.find(v => v.prog_id === 'AutoCAD.Application.22')?.prog_id || response.versions[0]?.prog_id)
        });
      } else {
        console.error('获取AutoCAD版本失败:', response.error);
        set({ isLoadingVersions: false });
      }
    } catch (error) {
      console.error('获取AutoCAD版本失败:', error);
      set({
        autocadVersions: [],
        isLoadingVersions: false
      });
    }
  },
  
  setSelectedProgId: (progId: string) => {
    set({ selectedProgId: progId });
  },
  
  connectToAutoCAD: async (progId?: string) => {
    const targetProgId = progId || get().selectedProgId;
    if (!targetProgId) {
      console.error('[STORE] No ProgID selected, aborting connection.');
      return false;
    }
    
    set({ isConnecting: true, selectionInfo: null }); // 连接时清空旧的选择信息
    try {
      const response = await connectToAutoCADAPI(targetProgId);
      
      if (response.success) {
        set({ isConnecting: false });
        await get().fetchAutoCADStatus();
        return true;
      } else {
        console.error('连接AutoCAD失败:', response.error);
        set({ isConnecting: false });
        return false;
      }
    } catch (error) {
      console.error('连接AutoCAD失败:', error);
      set({ isConnecting: false });
      return false;
    }
  },
  
  fetchAutoCADStatus: async () => {
    try {
      const response = await getAutoCADStatus();
      // 新的API直接返回扁平的状态对象
      if (response.success) {
        set({
          autocadStatus: {
            connected: response.connected,
            status: response.connected ? 'success' : 'idle',
            message: response.message,
          },
          documents: response.documents || [],
          activeDocument: response.active_document?.name || null,
        });
      } else {
        // API调用本身成功，但返回了业务逻辑上的失败
        set({
          autocadStatus: {
            connected: response.connected || false,
            status: 'error',
            message: response.error || '获取状态失败'
          },
          documents: [],
          activeDocument: null,
        });
        console.error('获取AutoCAD状态失败:', response.error, response.details);
      }
    } catch (error) {
      // 网络层面的错误
      set({
        autocadStatus: {
          connected: false,
          status: 'error',
          message: '网络或服务器错误'
        },
        documents: [],
        activeDocument: null,
      });
      console.error('获取AutoCAD状态失败:', error);
    }
  },
  
  clearAutoCADData: () => {
    set({
      autocadVersions: [],
      selectedProgId: null,
      autocadStatus: null,
      isLoadingVersions: false,
      isConnecting: false,
      documents: [],
      activeDocument: null,
      selectionInfo: null,
    });
  },

  setActiveDocument: async (docName: string) => {
    try {
      const response = await setActiveAutoCADDocument(docName);
      if (response.success && response.status) {
        const newStatus = response.status;
        set({
          autocadStatus: {
            connected: newStatus.connected,
            status: newStatus.connected ? 'success' : 'error',
            message: newStatus.message,
          },
          documents: newStatus.documents || [],
          activeDocument: newStatus.active_document?.name || null,
          selectionInfo: null, // 切换文档后清空旧的选择信息
        });
      } else {
        console.error('激活文档失败:', response.error);
        // 可以在这里添加一个错误状态更新
      }
    } catch (error) {
      console.error('激活文档失败:', error);
    }
  },

  getPolygonFromSelection: async () => {
    set({ selectionInfo: null }); // 开始获取前先清空旧信息
    try {
      const { maxAngle, maxLength } = get(); // 从state中获取智能离散化参数
      const response = await getAutoCADSelectionAPI({
        max_angle_deg: maxAngle,
        max_length: maxLength,
      }); // 传递给API
      set({ selectionInfo: response }); // 存储完整的返回结果，包括成功或失败信息

      if (response.success && response.data?.polygon) {
        // 如果成功，用获取到的多边形更新主多边形状态
        set({ polygon: response.data.polygon });
      }
    } catch (error: any) {
      console.error('从AutoCAD获取选择区域失败:', error);
      // 确保即使在捕获到异常时也更新状态
      set({
        selectionInfo: {
          success: false,
          error: error.message || '发生未知网络错误'
        }
      });
    }
  },

  setMaxAngle: (angle) => set({ maxAngle: angle }),
  setMaxLength: (length) => set({ maxLength: length }),
}));
