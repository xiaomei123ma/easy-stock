/**
 * src/api/log.ts
 * ---------------------------------------------------------------------------
 * 系统管理域 · 操作日志只读查询（D64 / #71 GET /logs，仅 ADMIN）。
 * 字段严格照 FR-67 第 970 行；页面只读，无处置 / 删除 / 重放 / 导出类操作。
 * ---------------------------------------------------------------------------
 */
import { get } from './request'
import type { PageQuery, PageResult } from './types'

export interface LogVO {
  /** D47：Long ID 由后端全局转 String 下发 */
  id: string
  username: string | null
  realName: string | null
  module: string | null
  operation: string | null
  requestMethod: string | null
  requestUrl: string | null
  ip: string | null
  costMs: number | null
  success: number
  errorMsg: string | null
  createTime: string
}

export interface LogQuery extends PageQuery {
  username?: string
  module?: string
  success?: number
  startDate?: string
  endDate?: string
}

/** #71 操作日志分页查询（非 ADMIN 返回 403） */
export function fetchLogs(params: LogQuery): Promise<PageResult<LogVO>> {
  return get<PageResult<LogVO>>('/logs', params)
}
