package com.easystock.controller;

import com.easystock.domain.dto.ExportReportDTO;
import com.easystock.service.ReportExportService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * 报表导出接口（{@code #70 POST /api/reports/export}，D64 / FR-66）。
 *
 * <p>成功时直接写 {@code .xlsx} 二进制流；参数校验或超 10 万行失败时由
 * {@code GlobalExceptionHandler} 按 D46 返回 HTTP 200 + {@code body.code=400/403/409}。
 * 权限在 Service 按 {@code reportType} 二选一判定（{@code report:sales} / {@code report:profit}）。
 */
@Tag(name = "报表中心", description = "报表导出 Excel（#70，D64）")
@RestController
@RequestMapping("/api/reports")
@RequiredArgsConstructor
public class ReportExportController {

    private final ReportExportService reportExportService;

    @Operation(summary = "#70 报表导出 Excel",
            description = "按当前筛选条件导出 .xlsx，内容与页面可见列一致（含角色隔离列）；"
                    + "单次上限 10 万行，超出返回 body.code=409（D46 / BR-66-2）。")
    @PostMapping("/export")
    public void export(@Valid @RequestBody ExportReportDTO dto, HttpServletResponse response) {
        reportExportService.exportExcel(dto, response);
    }
}
