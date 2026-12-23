package com.easystock.service;

import com.easystock.common.PageQuery;
import com.easystock.common.PageResult;
import com.easystock.domain.vo.LogVO;

/**
 * 操作日志只读查询（{@code #71}，D64 / FR-67 / BR-67-1~3）。
 *
 * <p>仅 ADMIN（{@code log:view}）可调用；按 {@code create_time} 倒序；
 * 保留 180 天由运维/数据库策略承担，本服务只提供查询，不做清理与导出。
 */
public interface LogQueryService {

    PageResult<LogVO> queryLogs(PageQuery pageQuery, String username, String module,
                                Integer success, String startDate, String endDate);
}
