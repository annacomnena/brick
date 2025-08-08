import axios from 'axios';

// 创建axios实例
const apiService = axios.create({
  baseURL: '/api',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// 请求拦截器
apiService.interceptors.request.use(
  (config) => {
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// 响应拦截器
apiService.interceptors.response.use(
  (response) => {
    return response.data;
  },
  (error) => {
    console.error('API Error:', error);
    return Promise.reject(error);
  }
);

// 类型定义
// --- 新增：离散化参数与弧段折线结构 ---
export interface TessellationConfig {
  max_angle_deg?: number; // 单位：度
  max_length?: number; // 单位：米（与 polygon 相同）
}

export interface BulgePolyline {
  vertices: number[][]; // [[x, y], ...] 单位：米
  bulges: number[]; // 与顶点对应的 bulge 值
  closed: boolean;
}

export interface OptimizationRequest {
  polygon: number[][]; // 兼容旧版：始终保留
  tile_preset: string;
  weight_preset: string;
  method: string;
  max_iterations?: number;
  optimization_preset?: string;
  // 新增：引擎与输入几何类型
  geometry_input?: 'polygon' | 'bulge';
  polyline?: BulgePolyline; // 当 geometry_input = 'bulge' 时应提供
  clip_engine?: string; // 显式指定几何引擎
  // 新增：延迟离散化配置（供非OCC引擎使用）
  tessellation?: TessellationConfig;
  custom_params?: {
    angle_steps?: number;
    offset_x_steps?: number;
    offset_y_steps?: number;
    gap_steps?: number;
    // 兼容：之前将 clip_engine 放在 custom_params 的用法
    clip_engine?: string;
  };
}

export interface StartOptimizationResult {
  success: boolean;
  task_id?: string;
  error?: string;
}

export interface StopOptimizationResult {
  success: boolean;
  message?: string;
  error?: string;
}

export interface OptimizationStatus {
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelling' | 'cancelled';
  progress: number;
  message: string;
  current_best_score: number;
  error?: string;
}

export interface OptimizationStatusResult {
  success: boolean;
  task?: OptimizationStatus;
  error?: string;
}

export interface OptimizationResult {
  success: boolean;
  data?: {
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
    total_evaluated: number; // 新增
    all_results_count?: number;
  };
  error?: string;
}

export interface AllResultsItem {
  id: number;
  params: any;
  score: number;
  metrics: any;
}

export interface AllResultsData {
  results: AllResultsItem[];
  total: number;
  page: number;
  limit: number;
  sort_by: string;
  order: string;
}

export interface AllResultsResponse {
  success: boolean;
  data: AllResultsData;
  error?: string;
}

export interface ValidationResult {
  success: boolean;
  valid?: boolean;
  area?: number;
  vertices?: number;
  error?: string;
}


// AutoCAD相关类型定义
export interface AutoCADStatusResult {
  success: boolean;
  connected: boolean;
  message: string;
  prog_id?: string;
  documents?: AutoCADDocument[];
  active_document?: AutoCADDocument | null;
  error?: string;
  details?: any;
}

export interface GetSelectionParams {
  // 新增：几何模式与预览离散化
  geometry_mode?: 'polygon' | 'bulge';
  preview_tessellate?: boolean;
  engine?: string; // 可选：用于后端选择最合适的预览策略
  // 离散化约束
  max_angle_deg?: number;
  max_length?: number;
}

export interface TessellationStats {
  min_length: number;
  max_length: number;
  avg_length: number;
  total_length: number;
  edge_count: number;
}

export interface AutoCADSelectionResult {
  success: boolean;
  data?: {
    // 新增：当以 bulge 模式获取时返回的原始几何
    polyline?: BulgePolyline;
    // 预览用折线（米，Y朝上），兼容旧字段名 polygon
    preview_polygon?: number[][];
    polygon?: number[][];
    info: {
      vertex_count: number;
      object_type: string;
      object_id: number;
      closed?: boolean;
      source?: string;
      tessellation_stats?: TessellationStats;
    };
  };
  error?: string;
}

export interface AutoCADConnectResult {
  success: boolean;
  message?: string;
  error?: string;
}

export interface AutoCADVersion {
  name: string;
  prog_id: string;
}

export interface AutoCADVersionsResult {
  success: boolean;
  versions: AutoCADVersion[];
  error?: string;
}

export interface AutoCADDocument {
  name: string;
  path: string;
  is_active: boolean;
}

export interface AutoCADDocumentsResult {
  success: boolean;
  documents: AutoCADDocument[];
  active_document: string;
  error?: string;
}

export interface AutoCADSetActiveDocumentResult {
    success: boolean;
    message?: string;
    status?: AutoCADStatusResult;
    error?: string;
}

export interface PresetsResult {
  success: boolean;
  data: {
    tiles: any;
    weights: any;
    scenarios: any;
  };
  error?: string;
}

export interface SavePresetRequest {
  name: string;
  width: number;
  height: number;
}

export interface SavePresetResult {
  success: boolean;
  message?: string;
  data?: any;
  error?: string;
}

export interface LayoutResult {
  success: boolean;
  layout?: any;
  error?: string;
}

// 历史任务相关类型定义
export interface TaskInfo {
  id: string;
  created_at: string;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelling' | 'cancelled';
  result_count: number;
  best_score: number;
  message: string;
}

export interface TasksResult {
  success: boolean;
  tasks: TaskInfo[];
  error?: string;
}

export interface DeleteTaskResult {
  success: boolean;
  message?: string;
  error?: string;
}

// 几何引擎相关类型定义
export interface GeometryEngineInfo {
  current_engine: string;
  engine_availability: {
    [key: string]: boolean;
  };
  engine_descriptions: {
    [key: string]: string;
  };
}

export interface GeometryEngineResult {
  success: boolean;
  data?: GeometryEngineInfo;
  error?: string;
}

// API方法
export const api = {
  get: apiService.get,
  post: apiService.post,
  delete: apiService.delete,
};

export const healthCheck = async () => {
  return api.get('/health');
};

export const getGeometryEngine = async (): Promise<GeometryEngineResult> => {
  return api.get('/geometry-engine');
};

export const startOptimization = async (request: OptimizationRequest): Promise<StartOptimizationResult> => {
  return api.post('/optimize/start', request);
};

export const getOptimizationStatus = async (taskId: string): Promise<OptimizationStatusResult> => {
  // Use a shorter timeout for status polling to fail fast
  return api.get(`/optimize/status/${taskId}`, { timeout: 5000 });
};

export const getOptimizationResult = async (taskId: string): Promise<OptimizationResult> => {
  return api.get(`/optimize/result/${taskId}`);
};

export const getOptimizationResults = async (
  taskId: string,
  page: number,
  limit: number,
  sortBy: string,
  order: string
): Promise<AllResultsResponse> => {
  return api.get(`/optimize/results/${taskId}`, {
    params: {
      page,
      limit,
      sort_by: sortBy,
      order,
    },
  });
};

export const stopOptimization = async (taskId: string): Promise<StopOptimizationResult> => {
  return api.post(`/optimize/stop/${taskId}`);
};

export const getResultLayout = async (itemId: number): Promise<LayoutResult> => {
  return api.post('/result/layout', { item_id: itemId });
};

export const validatePolygon = async (polygon: number[][]): Promise<ValidationResult> => {
  return api.post('/validate/polygon', { polygon });
};

export const exportResultAsDxf = async (resultItemId: number): Promise<Blob> => {
  // We expect a file blob in return, so we configure axios specifically for this request.
  return apiService.post('/export/dxf',
    { result_item_id: resultItemId },
    {
      responseType: 'blob',
      // Override the default JSON response interceptor for this call
      transformResponse: [(data) => data],
    }
  );
};

// AutoCAD相关API方法
export const getAutoCADStatus = async (): Promise<AutoCADStatusResult> => {
  // 添加时间戳参数 `_` 来防止GET请求被浏览器缓存
  return api.get(`/autocad/status?_=${new Date().getTime()}`);
};

export const getAutoCADSelection = async (params?: GetSelectionParams): Promise<AutoCADSelectionResult> => {
  return api.post('/autocad/get_selection', params);
};

export const connectToAutoCAD = async (progId: string): Promise<AutoCADConnectResult> => {
  return api.post('/autocad/connect', { prog_id: progId });
};

export const getAutoCADVersions = async (): Promise<AutoCADVersionsResult> => {
  return api.get('/autocad/versions');
};

export const setActiveAutoCADDocument = async (docName: string): Promise<AutoCADSetActiveDocumentResult> => {
  return api.post('/autocad/documents/set_active', { doc_name: docName });
};

export const drawLayoutInAutoCAD = async (resultItemId: number): Promise<{ success: boolean; message?: string; error?: string; }> => {
  return api.post('/autocad/draw_layout', { result_item_id: resultItemId });
};

// 导出预设获取函数（用于系统测试等）
export const getPresets = async (): Promise<PresetsResult> => {
  return api.get('/presets');
};

export const saveTilePreset = async (preset: SavePresetRequest): Promise<SavePresetResult> => {
  return api.post('/presets/tile', preset);
};

// 历史任务相关API方法
export const getTasks = async (): Promise<TasksResult> => {
  return api.get('/tasks');
};

export const deleteTask = async (taskId: string): Promise<DeleteTaskResult> => {
  return api.delete(`/task/${taskId}`);
};

export default apiService;
