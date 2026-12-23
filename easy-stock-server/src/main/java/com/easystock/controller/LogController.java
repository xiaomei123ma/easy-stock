package com.easystock.controller;

import com.easystock.common.PageQuery;
import com.easystock.common.PageResult;
import com.easystock.common.Result;
import com.easystock.domain.vo.LogVO;
import com.easystock.service.LogQueryService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * 操作日志只读查询（{@code #71 GET /api/logs}，D64 / FR-67）。
 *
 * <p>原由 D41 / D44 / D49 删除，D64 授权恢复对外查询接口与 {@code log:view} 权限码；
 * 仅 ADMIN 可见，非管理员由 {@code @RequirePermission("log:view")} 返回 403。
 */
@Tag(name = "系统管理", description = "操作日志只读查询（#71，仅 ADMIN）")
@RestController
@RequestMapping("/api/logs")
@RequiredArgsConstructor
public class LogController {

    private final LogQueryService logQueryService;

    @Operation(summary = "#71 操作日志分页查询",
            description = "仅 ADMIN（log:view）；按 create_time 倒序；只读，无处置/删除/导出操作（D64）。")
    @GetMapping
    public Result<PageResult<LogVO>> list(PageQuery pageQuery,
                                          @RequestParam(required = false) String username,
                                          @RequestParam(required = false) String module,
                                          @RequestParam(required = false) Integer success,
                                          @RequestParam(required = false) String startDate,
                                          @RequestParam(required = false) String endDate) {
        return Result.ok(logQueryService.queryLogs(pageQuery, username, module, success, startDate, endDate));
    }
}
