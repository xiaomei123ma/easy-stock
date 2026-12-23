package com.easystock.service.impl;

import com.alibaba.excel.EasyExcel;
import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.easystock.common.BizException;
import com.easystock.common.ErrorCode;
import com.easystock.domain.dto.ExportReportDTO;
import com.easystock.domain.enums.GroupByEnum;
import com.easystock.domain.vo.ReportAggVO;
import com.easystock.mapper.ReportMapper;
import com.easystock.security.UserContext;
import com.easystock.service.ReportExportService;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.io.IOException;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/**
 * 报表导出实现（{@code #70}，D64 / FR-66）。
 *
 * <p>复用 {@link ReportMapper} 的聚合 SQL 口径：硬带 {@code o.status = 2}、
 * 按 {@code order_date} 过滤、成本读 {@code unit_cost} 快照；
 * 角色裁剪在 Service 完成（与 {@link ReportServiceImpl} 同口径），
 * 绝不因为导出把非 ADMIN 不该看的列漏出去（BR-RPT-05 / D10 / D45）。
 *
 * <p><b>10 万行上限（BR-66-2）</b>：先查总数再开流，超限直接抛 409，
 * 避免响应流已经开始写才发现超限而无法返回 {@code body.code}。
 */
@Service
@RequiredArgsConstructor
public class ReportExportServiceImpl implements ReportExportService {

    /** BR-66-2 单次导出上限。 */
    private static final int MAX_EXPORT_ROWS = 100_000;

    private static final BigDecimal ZERO_2 = BigDecimal.ZERO.setScale(2);

    private static final BigDecimal ZERO_4 = BigDecimal.ZERO.setScale(4);

    private final ReportMapper reportMapper;

    @Override
    public void exportExcel(ExportReportDTO dto, HttpServletResponse response) {
        String type = dto.getReportType() == null ? "" : dto.getReportType().trim().toUpperCase();
        boolean isProfit = "PROFIT".equals(type);
        if (!isProfit && !"SALES".equals(type)) {
            throw ErrorCode.BAD_REQUEST.exception("报表类型只支持 SALES 或 PROFIT");
        }
        // 权限按 reportType 二选一，走与 PermissionAspect 同一份 sys_permission.perm_code
        String required = isProfit ? "report:profit" : "report:sales";
        if (!UserContext.hasPermission(required)) {
            throw ErrorCode.FORBIDDEN.exception();
        }

        LocalDate start = parseDay(dto.getStartDate(), "开始日期");
        LocalDate end = parseDay(dto.getEndDate(), "结束日期");
        if (start.isAfter(end)) {
            throw ErrorCode.BAD_REQUEST.exception("开始日期不能晚于结束日期");
        }
        GroupByEnum dimension = GroupByEnum.of(dto.getGroupBy());
        if (dimension == null) {
            dimension = GroupByEnum.PRODUCT;
        }
        if (isProfit && !dimension.isSupportedByProfit()) {
            throw ErrorCode.BAD_REQUEST.exception("利润报表分组维度只支持 PRODUCT 或 MONTH");
        }

        boolean ownOnly = isSales();
        boolean hideAmount = isWarehouse();
        // 一次取全量（上限 +1 用于精确判断超限），并按与页面一致的维度聚合
        Page<ReportAggVO> page = Page.of(1, MAX_EXPORT_ROWS + 1);
        IPage<ReportAggVO> paged = isProfit
                ? reportMapper.selectProfitRows(page, dimension.getCode(), start, end)
                : reportMapper.selectSalesRows(page, dimension.getCode(), start, end, ownOnly, UserContext.getUserId());

        long total = paged.getTotal();
        if (total > MAX_EXPORT_ROWS) {
            throw ErrorCode.CONFLICT.exception("导出数据量过大，请缩小查询区间");
        }

        List<List<Object>> rows = new ArrayList<>();
        rows.add(isProfit
                ? List.of("排名", "分组", "数量", "销售额", "销售成本", "毛利", "毛利率")
                : List.of("排名", "分组", "数量", "销售额", "订单数", "均价"));
        List<ReportAggVO> records = paged.getRecords();
        for (int i = 0; i < records.size(); i++) {
            ReportAggVO agg = records.get(i);
            if (isProfit) {
                BigDecimal sales = nvl(agg.getSalesAmount(), ZERO_2);
                BigDecimal gross = nvl(agg.getGrossProfit(), ZERO_2);
                rows.add(Arrays.asList(
                        i + 1,
                        agg.getGroupKey(),
                        nvl(agg.getQuantity(), BigDecimal.ZERO),
                        sales,
                        nvl(agg.getCostAmount(), ZERO_2),
                        gross,
                        rate(gross, sales)));
            } else {
                // Arrays.asList 允许 null；List.of 遇 null 会抛 NPE（WAREHOUSE 隐藏金额列）
                rows.add(Arrays.asList(
                        i + 1,
                        agg.getGroupKey(),
                        nvl(agg.getQuantity(), BigDecimal.ZERO),
                        // D20 / D45：WAREHOUSE 金额列不写出，不是 0
                        hideAmount ? null : nvl(agg.getAmount(), BigDecimal.ZERO),
                        agg.getOrderCount(),
                        hideAmount ? null : nvl(agg.getAvgPrice(), BigDecimal.ZERO)));
            }
        }

        String filename = (isProfit ? "利润报表_" : "销量报表_") + start + "_" + end + ".xlsx";
        response.setContentType("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet");
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        String encoded = URLEncoder.encode(filename, StandardCharsets.UTF_8).replace("+", "%20");
        response.setHeader("Content-Disposition", "attachment; filename*=UTF-8''" + encoded);
        try {
            EasyExcel.write(response.getOutputStream())
                    .sheet(isProfit ? "利润报表" : "销量报表")
                    .doWrite(rows);
        } catch (IOException e) {
            throw ErrorCode.INTERNAL_ERROR.exception();
        }
    }

    private static LocalDate parseDay(String s, String label) {
        if (!StringUtils.hasText(s)) {
            throw ErrorCode.BAD_REQUEST.exception(label + "不能为空");
        }
        try {
            return LocalDate.parse(s.trim());
        } catch (DateTimeParseException e) {
            throw ErrorCode.BAD_REQUEST.exception(label + "格式应为 yyyy-MM-dd");
        }
    }

    private static BigDecimal nvl(BigDecimal v, BigDecimal fallback) {
        return v == null ? fallback : v;
    }

    /** 与 #60 同口径：毛利率 0–1，4 位 HALF_UP，分母 ≤ 0 返回 0。 */
    private static BigDecimal rate(BigDecimal grossProfit, BigDecimal salesAmount) {
        if (salesAmount == null || salesAmount.compareTo(BigDecimal.ZERO) <= 0) {
            return ZERO_4;
        }
        return nvl(grossProfit, ZERO_2).divide(salesAmount, 4, RoundingMode.HALF_UP);
    }

    private static boolean isSales() {
        return "SALES".equals(UserContext.getRoleCode());
    }

    private static boolean isWarehouse() {
        return "WAREHOUSE".equals(UserContext.getRoleCode());
    }
}
