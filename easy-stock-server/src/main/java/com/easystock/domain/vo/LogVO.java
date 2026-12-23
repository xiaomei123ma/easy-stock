package com.easystock.domain.vo;

import lombok.Data;

import java.io.Serializable;
import java.time.LocalDateTime;

/**
 * 操作日志行（{@code #71 GET /logs}，D64 / FR-67 第 970 行）。
 *
 * <p>字段严格照 SRS FR-67 输出定义，不新增字段、不加处置类操作；
 * {@code id} 为 Long，由 {@code JacksonConfig} 按 D47 全局转 String 下发。
 * 数据源为已有表 {@code sys_operation_log}（14 张表不变），{@code LogAspect} 的 AOP 落库逻辑不动。
 */
@Data
public class LogVO implements Serializable {

    private static final long serialVersionUID = 1L;

    private Long id;

    private String username;

    private String realName;

    private String module;

    private String operation;

    private String requestMethod;

    private String requestUrl;

    private String ip;

    /** 耗时（毫秒），非 ID 数值保持 JSON 数字。 */
    private Integer costMs;

    /** 1 成功 / 0 失败。 */
    private Integer success;

    private String errorMsg;

    private LocalDateTime createTime;
}
