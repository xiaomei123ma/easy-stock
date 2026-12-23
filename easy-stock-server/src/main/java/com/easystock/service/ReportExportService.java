package com.easystock.service;

import com.easystock.domain.dto.ExportReportDTO;
import jakarta.servlet.http.HttpServletResponse;

/**
 * 报表 Excel 导出（{@code #70 POST /reports/export}，D64 / FR-66 / BR-66-1~2）。
 *
 * <p>导出内容与页面可见列一致（含角色隔离后的列），汇总由后端聚合（BR-70-1），
 * 单行上限 100000，超出按 D46 返回 body.code=409。
 */
public interface ReportExportService {

    void exportExcel(ExportReportDTO dto, HttpServletResponse response);
}
