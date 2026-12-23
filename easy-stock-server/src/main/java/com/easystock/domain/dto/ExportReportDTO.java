package com.easystock.domain.dto;

import jakarta.validation.constraints.NotBlank;
import lombok.Data;

import java.io.Serializable;

/**
 * 报表导出入参（{@code #70 POST /reports/export}，D64 / FR-66）。
 *
 * <p>复用 P15 销量报表 / P16 利润报表当前筛选条件，不分页、导出全量符合筛选的行；
 * 列名与可见性必须与页面可见列一致（含角色隔离后的列，BR-RPT-05 / D45）。
 */
@Data
public class ExportReportDTO implements Serializable {

    private static final long serialVersionUID = 1L;

    /** SALES 销量报表 / PROFIT 利润报表。 */
    @NotBlank(message = "报表类型不能为空")
    private String reportType;

    /** 开始日期 yyyy-MM-dd。 */
    @NotBlank(message = "开始日期不能为空")
    private String startDate;

    /** 结束日期 yyyy-MM-dd。 */
    @NotBlank(message = "结束日期不能为空")
    private String endDate;

    /** 分组维度：SALES 支持 PRODUCT/CATEGORY/CUSTOMER/MONTH；PROFIT 支持 PRODUCT/MONTH。默认 PRODUCT。 */
    private String groupBy;
}
