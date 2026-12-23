<!--
  views/system/log/index.vue —— P18 操作日志 `/system/log`（仅 ADMIN，D64 新增第 16 页）
  ---------------------------------------------------------------------------
  接口：#71 GET /api/logs（对应 FR-67 / BR-67-1~3，字段照 SRS 第 970 行）。

  硬约束：
  - 只读页面：无处置 / 删除 / 重放 / 导出类操作（D64 第六节第 5 条）。
  - D46：本页不判断任何业务码、不拼错误文案；403 / 400 由 request.ts 统一按 body.code 弹出。
  - D47：id 为 string；costMs / total 等计数与耗时保持 JSON 数字，不串化。
  - AOP 落库由后端 LogAspect 负责，本页只查询 sys_operation_log 已有数据。
-->
<template>
  <div class="log-page">
    <header class="page-head">
      <div>
        <h1 class="page-head__title">操作日志</h1>
        <p class="page-head__sub">只读审计留痕，按操作时间倒序，由服务端自动记录已通过鉴权的写操作</p>
      </div>
      <el-tag type="info" effect="light" disable-transitions>仅管理员可见</el-tag>
    </header>

    <section class="es-card log-filter">
      <div class="log-filter__line">
        <el-input v-model="query.username" placeholder="操作账号" clearable style="width: 160px" />
        <el-input v-model="query.module" placeholder="模块名精确匹配" clearable style="width: 180px" />
        <el-select v-model="query.success" placeholder="执行结果" clearable style="width: 130px">
          <el-option label="成功" :value="1" />
          <el-option label="失败" :value="0" />
        </el-select>
        <el-date-picker
          v-model="dateRange"
          type="daterange"
          value-format="YYYY-MM-DD"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
          unlink-panels
          style="width: 260px"
        />
        <div class="log-filter__spacer" />
        <el-button type="primary" :loading="loading" @click="reload">搜索</el-button>
        <el-button @click="reset">重置</el-button>
      </div>
    </section>

    <section class="es-card log-table-card">
      <el-table :data="rows" v-loading="loading" stripe border style="width: 100%" empty-text="暂无操作日志">
        <el-table-column prop="createTime" label="操作时间" width="170" show-overflow-tooltip />
        <el-table-column prop="username" label="操作账号" width="120" show-overflow-tooltip />
        <el-table-column prop="realName" label="姓名" width="110" show-overflow-tooltip />
        <el-table-column prop="module" label="模块" width="120" show-overflow-tooltip />
        <el-table-column prop="operation" label="操作描述" min-width="180" show-overflow-tooltip />
        <el-table-column prop="requestMethod" label="方法" width="85" />
        <el-table-column prop="requestUrl" label="请求路径" min-width="200" show-overflow-tooltip />
        <el-table-column prop="ip" label="来源 IP" width="130" show-overflow-tooltip />
        <el-table-column prop="costMs" label="耗时(ms)" width="95" align="right" />
        <el-table-column label="结果" width="85" align="center">
          <template #default="{ row }">
            <el-tag :type="row.success === 1 ? 'success' : 'danger'" effect="light" disable-transitions>
              {{ row.success === 1 ? '成功' : '失败' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="errorMsg" label="异常摘要" min-width="180" show-overflow-tooltip />
      </el-table>

      <div class="log-pager">
        <el-pagination
          v-model:current-page="query.pageNum"
          v-model:page-size="query.pageSize"
          :total="total"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="reload"
          @current-change="reload"
        />
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { fetchLogs, type LogQuery, type LogVO } from '@/api/log'

const loading = ref(false)
const rows = ref<LogVO[]>([])
const total = ref(0)
const dateRange = ref<[string, string] | null>(null)

const query = reactive<LogQuery>({
  pageNum: 1,
  pageSize: 10,
  username: '',
  module: '',
  success: undefined,
  startDate: undefined,
  endDate: undefined,
})

async function reload(): Promise<void> {
  query.startDate = dateRange.value?.[0] || undefined
  query.endDate = dateRange.value?.[1] || undefined
  loading.value = true
  try {
    const data = await fetchLogs({ ...query })
    rows.value = data.records || []
    total.value = data.total
  } catch {
    // 错误提示已由 request.ts 按 D46 统一弹出，本页不重复拼文案
    rows.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function reset(): void {
  query.pageNum = 1
  query.username = ''
  query.module = ''
  query.success = undefined
  dateRange.value = null
  void reload()
}

onMounted(() => {
  void reload()
})
</script>

<style scoped lang="scss">
.log-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.log-filter {
  padding: 16px 20px;
}
.log-filter__line {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
.log-filter__spacer {
  flex: 1;
}
.log-table-card {
  padding: 16px 20px;
}
.log-pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>
