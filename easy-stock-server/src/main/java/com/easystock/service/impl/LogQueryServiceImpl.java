package com.easystock.service.impl;

import com.easystock.common.PageQuery;
import com.easystock.common.PageResult;
import com.easystock.domain.vo.LogVO;
import com.easystock.security.RequirePermission;
import com.easystock.service.LogQueryService;
import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;

/**
 * 操作日志查询实现（{@code #71}，D64 覆盖 D41「无查询接口」与 D44 删除原 #70）。
 *
 * <p>与 {@code LogAspect} 一致使用 {@link JdbcTemplate} 直接读 {@code sys_operation_log}，
 * 不新增 Mapper XML、不新增数据库表（14 张表冻结、D40 三层数据口径不动）。
 * 所有条件一律 {@code ?} 占位符，无字符串拼接 SQL（§7.6 禁止项）。
 */
@Service
@RequiredArgsConstructor
public class LogQueryServiceImpl implements LogQueryService {

    private final JdbcTemplate jdbcTemplate;

    @Override
    @RequirePermission("log:view")
    public PageResult<LogVO> queryLogs(PageQuery pageQuery, String username, String module,
                                       Integer success, String startDate, String endDate) {
        StringBuilder where = new StringBuilder(" WHERE 1=1");
        List<Object> args = new ArrayList<>();

        if (StringUtils.hasText(username)) {
            where.append(" AND username LIKE ?");
            args.add("%" + username.trim() + "%");
        }
        if (StringUtils.hasText(module)) {
            where.append(" AND module = ?");
            args.add(module.trim());
        }
        if (success != null && (success == 0 || success == 1)) {
            where.append(" AND success = ?");
            args.add(success);
        }
        LocalDateTime start = parseStart(startDate);
        LocalDateTime end = parseEnd(endDate);
        if (start != null) {
            where.append(" AND create_time >= ?");
            args.add(start);
        }
        if (end != null) {
            where.append(" AND create_time < ?");
            args.add(end);
        }

        String from = " FROM sys_operation_log" + where;
        Integer total = jdbcTemplate.queryForObject("SELECT COUNT(1)" + from, Integer.class, args.toArray());
        int count = total == null ? 0 : total;
        int pageNum = pageQuery.getPageNumOrDefault();
        int pageSize = pageQuery.getPageSizeOrDefault();
        if (count == 0) {
            return PageResult.empty(pageNum, pageSize);
        }

        List<Object> pageArgs = new ArrayList<>(args);
        pageArgs.add(pageSize);
        pageArgs.add((long) (pageNum - 1) * pageSize);
        // BR-67-2：按 create_time 倒序；同秒多行再按 id 倒序保证稳定排序
        String sql = "SELECT id, username, real_name, module, operation, request_method, "
                + "request_url, ip, cost_ms, success, error_msg, create_time"
                + from + " ORDER BY create_time DESC, id DESC LIMIT ? OFFSET ?";

        List<LogVO> records = jdbcTemplate.query(sql, (rs, rowNum) -> {
            LogVO vo = new LogVO();
            vo.setId(rs.getLong("id"));
            vo.setUsername(rs.getString("username"));
            vo.setRealName(rs.getString("real_name"));
            vo.setModule(rs.getString("module"));
            vo.setOperation(rs.getString("operation"));
            vo.setRequestMethod(rs.getString("request_method"));
            vo.setRequestUrl(rs.getString("request_url"));
            vo.setIp(rs.getString("ip"));
            int cost = rs.getInt("cost_ms");
            vo.setCostMs(rs.wasNull() ? null : cost);
            vo.setSuccess(rs.getInt("success"));
            vo.setErrorMsg(rs.getString("error_msg"));
            vo.setCreateTime(rs.getTimestamp("create_time").toLocalDateTime());
            return vo;
        }, pageArgs.toArray());

        int pages = (count + pageSize - 1) / pageSize;
        return new PageResult<>(records, count, pageNum, pageSize, pages);
    }

    private static LocalDateTime parseStart(String s) {
        if (!StringUtils.hasText(s)) {
            return null;
        }
        try {
            return LocalDate.parse(s.trim()).atStartOfDay();
        } catch (DateTimeParseException e) {
            return null;
        }
    }

    private static LocalDateTime parseEnd(String s) {
        if (!StringUtils.hasText(s)) {
            return null;
        }
        try {
            return LocalDate.parse(s.trim()).plusDays(1).atStartOfDay();
        } catch (DateTimeParseException e) {
            return null;
        }
    }
}
