export interface ApiEnvelope<T = unknown> {
  success?: boolean
  message?: string
  data?: T
  code?: string
  detail?: string | ApiErrorDetail[]
}

export interface ApiErrorDetail {
  loc?: Array<string | number>
  msg?: string
  type?: string
}

export interface Pagination {
  page: number
  limit?: number
  page_size?: number
  total: number
  pages?: number
}

export interface PaginatedData<T> {
  items: T[]
  pagination?: Pagination
  total?: number
}

export interface AuthUser {
  id?: string
  username: string
  role: string
}

export interface LoginParams {
  username: string
  password: string
}

export interface RegisterParams extends LoginParams {
  role?: string
}

export interface LoginResult {
  token: string
  access_token: string
  token_type?: string
  expires_in?: number
  user?: AuthUser
}

export type DeviceStatus = 'online' | 'offline' | 'unknown' | string

export interface Device {
  id: string
  device_id?: string
  db_id?: string
  name: string
  platform: number
  platform_type?: number
  status: DeviceStatus
  is_online?: boolean
  last_heartbeat?: string
  battery?: number
  battery_mv?: number
  cpu_temp?: number
}

export interface DeviceRegisterParams {
  device_id?: string
  name: string
  platform?: number
  platform_type?: number
}

export interface DeviceUpdateParams {
  name?: string
  config_json?: Record<string, unknown>
}

export type ActionStatus = 'accepted' | 'rejected' | 'failed' | 'succeeded' | 'running' | 'timeout' | 'aborted'

export interface ControlResult {
  success: boolean
  message: string
  command_id?: string
}

export interface ControlApiResponse extends ApiEnvelope<ControlResult> {
  success: boolean
  message: string
  data?: ControlResult
}

export interface ActionCatalogResponse extends ApiEnvelope<{
  registry_version: string
  actions: Array<Record<string, unknown>>
}> {
  success: boolean
  message: string
  data: {
    registry_version: string
    actions: Array<Record<string, unknown>>
  }
}

export interface ProductActionCommand {
  action: string
  params?: Record<string, unknown>
}

export interface MappingSessionInfo {
  session_id: string
  session_key: string
  device_id: string
  status: string
  source_mode: string
  compute_job_id: string
  compute_status: string
  robot_stream_url: string
  frontend_ws_url: string
  required_streams: string[]
  optional_streams: string[]
  stream_contract: Record<string, unknown>
  created_at: string
}

export interface MapMetadata {
  id: string
  device_id?: string
  name: string
  created_at: string
  size?: number
  resolution?: number
  width?: number
  height?: number
  grid_quality?: 'high' | 'medium' | 'low'
}

export interface ConversationAction {
  type?: string
  action?: string
  command?: string
  params?: Record<string, unknown>
  device_id?: string
  status?: string
  command_id?: string
  result_message?: string
  label?: string
  name?: string
  url?: string
  page?: string
}

export interface ChatRequest {
  message: string
  device_id?: string
  conversation_id?: string
}

export interface ChatResponse {
  reply: string
  conversation_id: string
  actions?: ConversationAction[]
}

export interface ConversationSummary {
  id: string
  title?: string
  last_message?: string
  created_at: string
  pinned?: boolean
}

export interface ConversationListResponse {
  conversations: ConversationSummary[]
  total: number
}

export interface ConversationHistoryResponse {
  conversation_id?: string
  messages?: Array<{ role?: string; content?: string; actions?: ConversationAction[] }>
}

export interface SystemStatus {
  status: string
  version: string
  mqtt?: {
    host: string
    port: number
    connected: boolean
  }
}

export interface PerformanceInfo {
  cpu_percent?: number
  memory_percent?: number
  memory_used_mb?: number
  memory_total_mb?: number
  disk_percent?: number
  uptime_seconds?: number
  python_version?: string
  pid?: number
}

export interface ModuleInfo {
  name: string
  prefix: string
  endpoint_count: number
  status: string
}

export interface HalDeviceInfo {
  device_id: string
  name: string
  platform_type: number
  is_online: boolean
  last_heartbeat?: string
  battery_mv?: number | null
  cpu_temp?: number | null
}

export interface TelemetryRecord {
  id?: string
  device_id: string
  timestamp?: string | null
  battery_mv?: number | null
  cpu_temp?: number | null
  imu_data?: unknown
  extras?: unknown
}

export interface TelemetrySummary {
  device_id?: string
  count?: number
  latest?: TelemetryRecord
  [key: string]: unknown
}
