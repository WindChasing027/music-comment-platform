<template>
  <div class="dashboard-page">
    <h1 class="page-title">
      分析总览 <small>资源热度榜 · stats_daily 物化</small>
    </h1>
    <BRow>
      <!-- 统计卡：复用模板 Widget -->
      <BCol
        v-for="card in statCards"
        :key="card.title"
        xl="3"
        sm="6"
        xs="12"
      >
        <div class="pb-xlg h-100">
          <Widget
            class="h-100 mb-0"
            :title="card.title"
            close
          >
            <div class="d-flex justify-content-between align-items-center mb-lg">
              <h2>{{ card.value }}</h2>
              <i
                class="la text-success"
                :class="card.icon"
              />
            </div>
            <div class="d-flex flex-wrap justify-content-between">
              <div class="mt">
                <h6>{{ card.sub }}</h6>
                <p class="text-muted mb-0">
                  <small>{{ card.subLabel }}</small>
                </p>
              </div>
            </div>
          </Widget>
        </div>
      </BCol>

      <!-- 热度趋势 -->
      <BCol xs="12">
        <Widget
          title="<h5>热度 <span class='fw-semi-bold'>趋势</span></h5>"
          custom-header
          close
          collapse
        >
          <div class="d-flex align-items-center mb-3 gap-2 flex-wrap">
            <BFormSelect
              v-model="selectedThread"
              size="sm"
              style="max-width: 280px"
              :options="threadOptions"
            />
            <span class="text-muted small">最近 30 天 · 数据来源 stats_daily（存储过程 + Event 每日 01:00 刷新）</span>
          </div>
          <VChart
            :option="trendOption"
            autoresize
            style="height: 320px"
          />
          <SqlSnippet
            class="mt-3"
            :sql="trendSql"
            label="stats_daily 查询 SQL"
          />
        </Widget>
      </BCol>
    </BRow>

    <BRow>
      <!-- 点赞构成 donut -->
      <BCol
        xs="12"
        lg="5"
      >
        <Widget
          title="<h5>点赞总量 <span class='fw-semi-bold'>构成</span></h5>"
          custom-header
          close
        >
          <VChart
            :option="donutOption"
            autoresize
            style="height: 300px"
          />
        </Widget>
      </BCol>

      <!-- 资源热度榜 -->
      <BCol
        xs="12"
        lg="7"
      >
        <Widget
          title="<h5>资源 <span class='fw-semi-bold'>热度榜</span></h5>"
          body-class="widget-table-overflow"
          custom-header
        >
          <div class="table-responsive">
            <table class="table table-lg mb-0 requests-table">
              <thead>
                <tr class="text-muted">
                  <th>资源</th>
                  <th>类型</th>
                  <th>评论量</th>
                  <th>点赞总量</th>
                  <th>正面占比</th>
                  <th>热度指数</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="row in displayedRows"
                  :key="row.thread_id"
                >
                  <td class="fw-semi-bold">
                    {{ row.name }}
                  </td>
                  <td>
                    <BBadge :variant="row.resource_type === 'playlist' ? 'info' : 'primary'">
                      {{ row.resource_type === 'playlist' ? '歌单' : '歌曲' }}
                    </BBadge>
                  </td>
                  <td>{{ row.comment_count }}</td>
                  <td>{{ row.liked_total.toLocaleString() }}</td>
                  <td style="min-width: 120px">
                    <BProgress
                      style="height: 6px"
                      :variant="row.pos_ratio >= 0.6 ? 'success' : row.pos_ratio >= 0.4 ? 'warning' : 'danger'"
                      :value="Math.round(row.pos_ratio * 100)"
                      :max="100"
                    />
                    <small class="text-muted">{{ (row.pos_ratio * 100).toFixed(1) }}%</small>
                  </td>
                  <td>
                    <span class="fw-semi-bold">{{ row.heat_score }}</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <SqlSnippet
            class="m-3"
            :sql="overviewSql"
            label="视图 v_resource_overview 定义"
          />
        </Widget>
      </BCol>
    </BRow>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import Widget from '@/components/Widget/Widget.vue'
import SqlSnippet from '@/components/SqlSnippet/SqlSnippet.vue'
import VChart from 'vue-echarts'
import { setupEcharts } from './echartsSetup'
import { musicApi, type OverviewRow } from '@/api/music'
import { useResourceFilterStore } from '@/store/resourceFilter'
import { storeToRefs } from 'pinia'
import * as mock from './mock'

setupEcharts()

const filterStore = useResourceFilterStore()
const { selected: filterSelected } = storeToRefs(filterStore)

const rows = ref<OverviewRow[]>(mock.overview)
const summary = ref(mock.summary)
const selectedThread = ref(mock.overview[0].thread_id)
const trend = ref(mock.trend(selectedThread.value))

// 全局资源筛选：只影响资源榜单与环形图，统计卡保持全平台口径
const displayedRows = computed(() =>
  filterSelected.value.length
    ? rows.value.filter((r) => filterSelected.value.includes(r.thread_id))
    : rows.value,
)

const threadOptions = ref(mock.overview.map((o) => ({ value: o.thread_id, label: o.name })))

const statCards = computed(() => [
  { title: '评论总量', value: summary.value.total_comments, sub: `${summary.value.fresh_resources} 个资源新鲜`, subLabel: 'TTL < 24h', icon: 'la-comment text-success' },
  { title: '点赞总量', value: summary.value.total_likes.toLocaleString(), sub: `${summary.value.stale_resources} 个资源待重采`, subLabel: 'TTL 过期', icon: 'la-heart text-danger' },
  { title: '收录用户', value: summary.value.total_users, sub: '昵称脱敏入库', subLabel: 'user 表', icon: 'la-users text-info' },
  { title: '平均情感分', value: summary.value.avg_sentiment.toFixed(2), sub: '词典 + 规则打标', subLabel: '[-1, 1]', icon: 'la-smile text-success' },
])

const trendOption = computed(() => ({
  tooltip: { trigger: 'axis' },
  legend: { data: ['每日新增评论', '热度指数'] },
  grid: { left: 48, right: 56, top: 40, bottom: 32 },
  xAxis: { type: 'category', data: trend.value.dates },
  yAxis: [
    { type: 'value', name: '评论量' },
    { type: 'value', name: '热度', position: 'right' },
  ],
  series: [
    { name: '每日新增评论', type: 'bar', data: trend.value.comments, itemStyle: { color: '#3979f6' } },
    { name: '热度指数', type: 'line', yAxisIndex: 1, data: trend.value.heat, smooth: true, itemStyle: { color: '#47822B' }, areaStyle: { opacity: 0.12 } },
  ],
}))

const donutOption = computed(() => ({
  tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
  legend: { bottom: 0 },
  series: [{
    type: 'pie',
    radius: ['45%', '70%'],
    center: ['50%', '45%'],
    label: { show: false },
    data: displayedRows.value.map((r) => ({ name: r.name, value: r.liked_total })),
  }],
}))

const overviewSql = `CREATE VIEW v_resource_overview AS
SELECT thread_id, COUNT(*) AS comment_count,
       SUM(liked_count) AS liked_total,
       ROUND(0.4*LN(1+COUNT(*)) + 0.3*LN(1+SUM(liked_count))
             + 0.3*pos_ratio, 4) AS heat_score
FROM comment GROUP BY thread_id;`

const trendSql = `SELECT stat_date, comment_count, heat_score
FROM stats_daily
WHERE thread_id = 'R_SO_4_1851652156'
ORDER BY stat_date;  -- 存储过程 proc_refresh_stats_daily + Event 每日 01:00 自动物化`

onMounted(async () => {
  filterStore.loadOptions()
  const res = await musicApi.overview()
  rows.value = res.rows
  summary.value = res.summary
  if (res.rows.length) {
    threadOptions.value = res.rows.map((o) => ({ value: o.thread_id, label: o.name }))
    if (!res.rows.some((o) => o.thread_id === selectedThread.value)) {
      selectedThread.value = res.rows[0].thread_id
      trend.value = await musicApi.trend(selectedThread.value)
    }
  }
})

// 切换资源时刷新趋势
watch(selectedThread, async (id) => {
  trend.value = await musicApi.trend(id)
})
</script>

<style src="../../styles/Dashboard.scss" lang="scss" />
