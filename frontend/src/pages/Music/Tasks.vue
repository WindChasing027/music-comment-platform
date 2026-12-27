<template>
  <div class="dashboard-page">
    <h1 class="page-title">
      采集任务管理 <small>目标白名单 · 定时/手动 · 状态机下钻</small>
    </h1>

    <!-- 采集目标管理 -->
    <Widget
      v-if="visibleSections.targets"
      :class="num('targets') === 1 ? '' : 'mt-xlg'"
      :title="sectionTitles.targets"
      custom-header
      close
      @close="onWidgetClose('targets')"
    >
      <BForm
        class="px-2 pb-2 d-flex flex-wrap gap-2 align-items-end align-form"
        @submit.prevent="onAddTarget"
      >
        <BFormGroup
          label="资源类型"
          label-size="sm"
          style="width: 140px"
        >
          <BFormSelect
            v-model="targetForm.resourceType"
            size="sm"
            :options="[
              { value: 'playlist', text: '歌单' },
              { value: 'song', text: '歌曲' },
            ]"
          />
        </BFormGroup>
        <BFormGroup
          label="网易云 ID（纯数字）"
          label-size="sm"
          style="width: 220px"
        >
          <BFormInput
            v-model="targetForm.resourceId"
            size="sm"
            placeholder="如 7368188750"
          />
        </BFormGroup>
        <BButton
          size="sm"
          variant="primary"
          type="submit"
        >
          <i class="la la-plus me-1" />添加目标
        </BButton>
      </BForm>
      <div class="table-responsive">
        <table class="table table-sm mb-0 table-fixed-cols">
          <thead>
            <tr class="text-muted">
              <th style="width: 40%">
                资源名称
              </th>
              <th style="width: 26%">
                thread_id
              </th>
              <th style="width: 12%">
                类型
              </th>
              <th style="width: 12%">
                添加时间
              </th>
              <th style="width: 10%">
                操作
              </th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="t in targets"
              :key="t.target_id"
            >
              <td class="fw-semi-bold text-truncate">
                {{ t.name ?? t.thread_id }}
              </td>
              <td>
                <small class="text-muted">{{ t.thread_id }}</small>
              </td>
              <td>
                <BBadge :variant="t.resource_type === 'playlist' ? 'info' : 'primary'">
                  {{ t.resource_type === 'playlist' ? '歌单' : '歌曲' }}
                </BBadge>
              </td>
              <td class="text-muted small">
                {{ t.added_at }}
              </td>
              <td>
                <BButton
                  size="sm"
                  variant="outline-danger"
                  @click="confirmRemove = t"
                >
                  移除
                </BButton>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </Widget>

    <!-- 定时采集设置 -->
    <Widget
      v-if="visibleSections.schedule"
      :class="num('schedule') === 1 ? '' : 'mt-xlg'"
      :title="sectionTitles.schedule"
      custom-header
      close
      @close="onWidgetClose('schedule')"
    >
      <BForm
        class="px-2 pb-2 d-flex flex-wrap gap-3 align-items-end align-form"
        @submit.prevent="onSaveSchedule"
      >
        <BFormGroup
          label="定时开关"
          label-size="sm"
        >
          <BFormCheckbox
            v-model="schedule.enabled"
            switch
            size="lg"
          >
            {{ schedule.enabled ? '已开启（每日自动采集）' : '已关闭（每日自动采集）' }}
          </BFormCheckbox>
        </BFormGroup>
        <BFormGroup
          label="每日采集时刻"
          label-size="sm"
        >
          <BFormInput
            v-model="schedule.scheduleTime"
            size="sm"
            type="time"
            step="1"
            style="width: 150px"
          />
        </BFormGroup>
        <BFormGroup
          label="每目标页数"
          label-size="sm"
        >
          <BFormInput
            v-model.number="schedule.pagesPerTarget"
            size="sm"
            type="number"
            min="1"
            max="20"
            style="width: 110px"
          />
        </BFormGroup>
        <BButton
          size="sm"
          variant="primary"
          type="submit"
        >
          <i class="la la-save me-1" />保存设置
        </BButton>
        <small class="text-muted d-inline-block">
          最近自动采集：{{ schedule.lastRunAt ?? '—' }}（开关/时刻修改保存后 60 秒内生效）
        </small>
      </BForm>
    </Widget>

    <!-- 手动一键采集 -->
    <Widget
      v-if="visibleSections.manual"
      :class="num('manual') === 1 ? '' : 'mt-xlg'"
      :title="sectionTitles.manual"
      custom-header
      close
      @close="onWidgetClose('manual')"
    >
      <div class="pb-2">
        <div class="table-responsive">
          <table class="table table-sm mb-0 table-fixed-cols">
            <thead>
              <tr class="text-muted">
                <th style="width: 40%">
                  资源名称
                </th>
                <th style="width: 26%">
                  thread_id
                </th>
                <th style="width: 12%">
                  类型
                </th>
                <th style="width: 22%">
                  <BFormCheckbox
                    v-model="checkAll"
                    class="float-end me-1"
                  />
                </th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="t in targets"
                :key="t.thread_id"
              >
                <td class="fw-semi-bold text-truncate">
                  {{ t.name ?? t.thread_id }}
                </td>
                <td>
                  <small class="text-muted">{{ t.thread_id }}</small>
                </td>
                <td>
                  <BBadge :variant="t.resource_type === 'playlist' ? 'info' : 'primary'">
                    {{ t.resource_type === 'playlist' ? '歌单' : '歌曲' }}
                  </BBadge>
                </td>
                <td class="text-end">
                  <BFormCheckbox
                    v-model="checkedIds"
                    :value="t.thread_id"
                    class="float-end me-1"
                  />
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <BButton
          size="sm"
          variant="success"
          class="mt-2"
          :disabled="!checkedIds.length || collecting"
          @click="showCollectModal = true"
        >
          <i
            class="la"
            :class="collecting ? 'la-spinner la-spin' : 'la-play'"
          /> {{ collecting ? '采集中…' : `立即采集（已勾选 ${checkedIds.length} 个）` }}
        </BButton>
        <BAlert
          :model-value="true"
          variant="info"
          class="small py-2 mb-0 mt-2"
        >
          <small>
            勾选目标后点击「立即采集」，真实抓取网易云最新评论（每目标 {{ schedule.pagesPerTarget }} 页）；
            采集标记为「手动」，与定时采集的「自动」批次在蹿升热评榜页可分开分析。
          </small>
        </BAlert>
      </div>
    </Widget>

    <!-- 任务状态机（含逐页日志下钻） -->
    <Widget
      v-if="visibleSections.state"
      :class="num('state') === 1 ? '' : 'mt-xlg'"
      :title="sectionTitles.state"
      body-class="widget-table-overflow"
      custom-header
      close
      @close="onWidgetClose('state')"
    >
      <div class="table-responsive">
        <table class="table table-lg mb-0 requests-table">
          <thead>
            <tr class="text-muted">
              <th style="width: 36px" />
              <th>ID</th>
              <th>目标资源</th>
              <th>类型</th>
              <th>状态</th>
              <th>来源</th>
              <th>进度</th>
              <th>入库</th>
              <th>开始时间</th>
            </tr>
          </thead>
          <tbody>
            <template
              v-for="t in tasks"
              :key="t.task_id"
            >
              <tr
                class="task-row"
                :class="{ expanded: expandedTask === t.task_id }"
                @click="toggleExpand(t)"
              >
                <td class="text-center">
                  <i
                    class="la la-angle-down expand-icon"
                    :class="{ rotated: expandedTask === t.task_id }"
                  />
                </td>
                <td>#{{ t.task_id }}</td>
                <td>
                  <small class="fw-semi-bold">{{ resourceLabel(t.thread_id) }}</small>
                  <small class="d-block text-muted">{{ t.thread_id }}</small>
                  <small
                    v-if="t.error_msg"
                    class="d-block text-danger"
                  >{{ t.error_msg }}</small>
                </td>
                <td>
                  <BBadge :variant="t.task_type === 'full' ? 'secondary' : 'info'">
                    {{ t.task_type }}
                  </BBadge>
                </td>
                <td>
                  <BBadge :variant="statusVariant(t.status)">
                    {{ t.status }}
                  </BBadge>
                </td>
                <td>
                  <BBadge :variant="t.trigger_source === 'auto' ? 'secondary' : 'warning'">
                    {{ t.trigger_source === 'auto' ? '自动' : '手动' }}
                  </BBadge>
                </td>
                <td style="min-width: 110px">
                  <BProgress
                    v-if="t.total_pages"
                    style="height: 5px"
                    :variant="t.status === 'failed' ? 'danger' : 'success'"
                    :value="Math.round((t.done_pages / t.total_pages) * 100)"
                    :max="100"
                  />
                  <small class="text-muted">
                    {{ t.done_pages }}/{{ t.total_pages ?? '—' }} 页
                  </small>
                </td>
                <td>{{ t.comment_count }}</td>
                <td class="text-muted small">
                  {{ t.started_at ?? '—' }}
                </td>
              </tr>
              <tr
                v-if="expandedTask === t.task_id"
                :key="`log-${t.task_id}`"
                class="log-row"
              >
                <td colspan="9">
                  <div
                    v-if="logsLoading"
                    class="text-center py-3 small"
                  >
                    <i class="la la-spinner la-spin me-1" />加载逐页日志…
                  </div>
                  <table
                    v-else-if="(taskLogs[t.task_id] ?? []).length"
                    class="table table-sm mb-0"
                  >
                    <thead>
                      <tr class="text-muted">
                        <th>页</th>
                        <th>获取</th>
                        <th>状态</th>
                        <th>耗时</th>
                        <th>备注</th>
                        <th>时间</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr
                        v-for="l in taskLogs[t.task_id]"
                        :key="l.log_id"
                      >
                        <td>{{ l.page_no }}</td>
                        <td>{{ l.got_count }} 条</td>
                        <td>
                          <BBadge :variant="l.status === 'ok' ? 'success' : l.status === 'empty' ? 'warning' : 'danger'">
                            {{ l.status }}
                          </BBadge>
                        </td>
                        <td>{{ l.elapsed_ms }} ms</td>
                        <td class="text-muted small">
                          {{ l.message ?? '—' }}
                        </td>
                        <td class="text-muted small">
                          {{ l.created_at }}
                        </td>
                      </tr>
                    </tbody>
                  </table>
                  <div
                    v-else
                    class="text-center py-3 small"
                  >
                    该任务无逐页日志
                  </div>
                </td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>
    </Widget>

    <!-- 移除目标二次确认 -->
    <BModal
      v-model="showRemoveModal"
      title="确认移除采集目标"
      ok-title="确认移除"
      ok-variant="danger"
      cancel-title="取消"
      centered
      @ok="onRemoveTarget"
    >
      <p class="mb-2">
        即将移除：<span class="fw-semi-bold">{{ confirmRemove?.name ?? confirmRemove?.thread_id }}</span>
        <small class="text-muted d-block">{{ confirmRemove?.thread_id }}</small>
      </p>
      <p class="text-danger mb-0">
        <i class="la la-warning me-1" />移除后会<b>同时删除该资源已采集的全部数据</b>（评论、拉链快照、统计等），影响数据分析结果，确认移除吗？
      </p>
    </BModal>

    <!-- 手动采集确认 -->
    <BModal
      v-model="showCollectModal"
      title="确认手动采集"
      ok-title="确认采集"
      ok-variant="success"
      cancel-title="取消"
      centered
      @ok="onConfirmCollect"
    >
      <p class="mb-2">
        已勾选 <b>{{ checkedIds.length }}</b> 个采集目标：
      </p>
      <ul class="ps-3 mb-2">
        <li
          v-for="tid in checkedIds"
          :key="tid"
        >
          <span class="fw-semi-bold">{{ resourceLabel(tid) }}</span>
          <small class="text-muted ms-1">{{ tid }}</small>
        </li>
      </ul>
      <p class="text-muted small mb-0">
        采集标记为「手动」，串行执行（每目标 {{ schedule.pagesPerTarget }} 页），完成后可在任务状态机中查看结果。
      </p>
    </BModal>

    <!-- 右侧收起停靠栏 -->
    <div
      v-if="closedSections.length"
      class="section-dock"
    >
      <div class="dock-title">
        <i class="la la-archive" /> 已收起栏目
      </div>
      <button
        v-for="s in closedSections"
        :key="s.id"
        class="dock-btn"
        :title="s.title"
        @click="visibleSections[s.id] = true"
      >
        {{ s.label }}
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, reactive, onMounted } from 'vue'
import Widget from '@/components/Widget/Widget.vue'
import { musicApi, type CrawlTaskRow, type CrawlTargetRow, type OverviewRow } from '@/api/music'
import * as mock from './mock'
import { useToast } from '@/composables/useToast'

interface LogRow {
  log_id: number
  task_id: number
  page_no: number
  got_count: number
  status: string
  message: string | null
  elapsed_ms: number | null
  created_at: string
}

type SectionId = 'targets' | 'schedule' | 'manual' | 'state'

const SECTION_LABELS: Record<SectionId, string> = {
  targets: '目标管理',
  schedule: '定时设置',
  manual: '手动采集',
  state: '任务状态机',
}
const SECTION_ORDER: SectionId[] = ['targets', 'schedule', 'manual', 'state']

const targets = ref<CrawlTargetRow[]>(mock.crawlTargets)
const tasks = ref<CrawlTaskRow[]>(mock.crawlTasks)
const resourceRows = ref<OverviewRow[]>([])
const targetForm = ref({ resourceType: 'playlist' as 'playlist' | 'song', resourceId: '' })
const checkedIds = ref<string[]>([])
const collecting = ref(false)
const schedule = ref({
  enabled: false,
  scheduleTime: '02:00:00',
  pagesPerTarget: 3,
  lastRunAt: null as string | null,
})

// 任务状态机展开下钻
const expandedTask = ref<number | null>(null)
const taskLogs = ref<Record<number, LogRow[]>>({})
const logsLoading = ref(false)

// 栏目收起/恢复（X 关闭 → 重新编号 + 右侧停靠栏恢复）
const visibleSections = reactive<Record<SectionId, boolean>>({
  targets: true,
  schedule: true,
  manual: true,
  state: true,
})

const num = (id: SectionId): number =>
  SECTION_ORDER.filter(s => visibleSections[s]).indexOf(id) + 1

const sectionTitles = computed<Record<SectionId, string>>(() => ({
  targets: `<h5>${num('targets')}. 采集目标 <span class='fw-semi-bold'>管理</span>（白名单）</h5>`,
  schedule: `<h5>${num('schedule')}. 定时 <span class='fw-semi-bold'>采集设置</span></h5>`,
  manual: `<h5>${num('manual')}. 手动 <span class='fw-semi-bold'>一键采集</span></h5>`,
  state: `<h5>${num('state')}. 任务 <span class='fw-semi-bold'>状态机</span>（点击行展开逐页日志）</h5>`,
}))

const closedSections = computed(() =>
  SECTION_ORDER
    .filter(s => !visibleSections[s])
    .map(s => ({ id: s, label: SECTION_LABELS[s], title: SECTION_LABELS[s] })),
)

// 移除目标二次确认弹窗
const confirmRemove = ref<CrawlTargetRow | null>(null)
const showRemoveModal = computed({
  get: () => confirmRemove.value !== null,
  set: (v: boolean) => {
    if (!v) confirmRemove.value = null
  },
})

// 手动采集确认弹窗
const showCollectModal = ref(false)

// 表头全选/取消全选
const checkAll = computed({
  get: () => targets.value.length > 0 && checkedIds.value.length === targets.value.length,
  set: (v: boolean) => {
    checkedIds.value = v ? targets.value.map(t => t.thread_id) : []
  },
})

// thread_id → 中文名映射（白名单名 → 总览名 → thread_id 兜底）
const resourceName = computed(() => {
  const map = new Map(resourceRows.value.map((o) => [o.thread_id, o.name]))
  for (const t of targets.value) {
    if (t.name && !map.has(t.thread_id)) {
      map.set(t.thread_id, t.name)
    }
  }
  return map
})

function resourceLabel(threadId: string): string {
  return resourceName.value.get(threadId) ?? threadId
}

function statusVariant(status: string): 'success' | 'info' | 'danger' | 'secondary' {
  return status === 'success' ? 'success' : status === 'running' ? 'info' : status === 'failed' ? 'danger' : 'secondary'
}

function onWidgetClose(id: SectionId) {
  visibleSections[id] = false
}

async function toggleExpand(t: CrawlTaskRow) {
  if (expandedTask.value === t.task_id) {
    expandedTask.value = null
    return
  }
  expandedTask.value = t.task_id
  if (!taskLogs.value[t.task_id]) {
    logsLoading.value = true
    try {
      const logs = await musicApi.crawlLogs(t.task_id) as unknown as LogRow[]
      taskLogs.value[t.task_id] = logs ?? []
    } catch {
      taskLogs.value[t.task_id] = []
    } finally {
      logsLoading.value = false
    }
  }
}

async function reloadTargets() {
  targets.value = await musicApi.crawlTargets()
}

async function reload() {
  tasks.value = await musicApi.crawlTasks()
}

async function reloadSchedule() {
  const cfg = await musicApi.crawlSchedule()
  schedule.value = {
    enabled: !!cfg.enabled,
    scheduleTime: String(cfg.schedule_time ?? '02:00:00').slice(0, 8),
    pagesPerTarget: cfg.pages_per_target ?? 3,
    lastRunAt: cfg.last_run_at ?? null,
  }
}

async function onAddTarget() {
  const rid = targetForm.value.resourceId.trim()
  if (!rid || !/^\d+$/.test(rid)) {
    useToast().error('请输入纯数字的网易云歌单/歌曲 ID')
    return
  }
  await musicApi.addTarget({
    resource_type: targetForm.value.resourceType,
    resource_id: rid,
  })
  useToast().success(`目标已添加：${targetForm.value.resourceType === 'playlist' ? '歌单' : '歌曲'} ${rid}`)
  targetForm.value.resourceId = ''
  await reloadTargets()
}

async function onRemoveTarget() {
  const t = confirmRemove.value
  if (!t) return
  await musicApi.removeTarget(t.target_id)
  useToast().info(`目标已移除并清除其数据：${t.name ?? t.thread_id}`)
  confirmRemove.value = null
  await Promise.all([reloadTargets(), reload()])
}

async function onSaveSchedule() {
  const st = schedule.value.scheduleTime.trim()
  if (!/^\d{2}:\d{2}(:\d{2})?$/.test(st)) {
    useToast().error('采集时刻格式应为 HH:MM 或 HH:MM:SS')
    return
  }
  const normalized = st.length === 5 ? `${st}:00` : st
  await musicApi.saveCrawlSchedule({
    enabled: schedule.value.enabled,
    schedule_time: normalized,
    pages_per_target: Math.max(1, Math.min(20, schedule.value.pagesPerTarget || 3)),
  })
  useToast().success(`定时采集已${schedule.value.enabled ? '开启' : '关闭'}：每日 ${normalized}`)
  await reloadSchedule()
}

async function onConfirmCollect() {
  if (!checkedIds.value.length) return
  collecting.value = true
  try {
    await musicApi.crawlBatch([...checkedIds.value])
    useToast().success(`手动采集已启动（${checkedIds.value.length} 个目标，串行执行中）`)
    checkedIds.value = []
    await reload()
    // 采集约需 10 秒/目标，延迟再刷一次看结果
    setTimeout(reload, 10000)
  } finally {
    setTimeout(() => {
      collecting.value = false
      reload()
    }, 10000)
  }
}

onMounted(async () => {
  try {
    const res = await musicApi.overview()
    resourceRows.value = res.rows
  } catch {
    resourceRows.value = mock.overview
  }
  await reloadTargets()
  await reloadSchedule()
  await reload()
})
</script>

<style lang="scss" scoped>
.task-row {
  cursor: pointer;

  &:hover {
    background: rgba(57, 121, 246, 0.05);
  }

  &.expanded {
    background: rgba(57, 121, 246, 0.08);
  }

  .expand-icon {
    transition: transform 0.2s;
    color: #999;

    &.rotated {
      transform: rotate(180deg);
    }
  }
}

.log-row td {
  padding: 0.5rem 0.75rem;
  background: var(--input-bg, #3c4a8f) !important;
  color: var(--input-text, #e9ebf8) !important;
}

.log-row .table,
.log-row .table th,
.log-row .table td {
  color: var(--input-text, #e9ebf8) !important;
}

.log-row .table th,
.log-row .table td {
  background: transparent !important;
}

.log-row .text-muted {
  color: rgba(233, 235, 248, 0.55) !important;
}

.collect-list {
  max-width: 520px;
}

.align-form > * {
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
}

// 按钮自身保持横向布局：图标与文字同一行，略加宽
.align-form > .btn {
  flex-direction: row;
  align-items: center;
  justify-content: center;
  white-space: nowrap;
  min-width: 110px;
}

.align-form .btn {
  height: 30px;
  padding-top: 0;
  padding-bottom: 0;
  display: inline-flex;
  align-items: center;
}

// 两个表格列宽一致（资源名称/thread_id/类型 三列跨表对齐）
.table-fixed-cols {
  table-layout: fixed;
}

.section-dock {
  position: fixed;
  right: 16px;
  top: 40%;
  z-index: 1050;
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 10px;
  background: #3979f6;
  border-radius: 10px;
  box-shadow: 0 6px 18px rgba(20, 40, 90, 0.35);

  .dock-title {
    color: #fff;
    font-size: 12px;
    font-weight: 600;
    margin-bottom: 2px;
  }

  .dock-btn {
    border: none;
    background: rgba(255, 255, 255, 0.16);
    color: #fff;
    font-size: 12px;
    padding: 4px 10px;
    border-radius: 14px;
    cursor: pointer;
    transition: background 0.15s;

    &:hover {
      background: rgba(255, 255, 255, 0.32);
    }
  }
}
</style>

<style src="../../styles/Dashboard.scss" lang="scss" />
