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
            <span class="text-muted small">
              跟随右上角「资源筛选」：选中 {{ trendResources.length }} 个资源，各画一条热度曲线 ·
              最近 30 天 · 数据来源 stats_daily（存储过程 + Event 每日 01:00 刷新）
            </span>
          </div>
          <VChart
            :option="trendOption"
            autoresize
            style="height: 480px"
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
        class="d-flex"
      >
        <Widget
          class="w-100 h-100 mb-0"
          title="<h5>点赞总量 <span class='fw-semi-bold'>构成</span></h5>"
          custom-header
          close
        >
          <VChart
            :option="donutOption"
            autoresize
            style="height: 340px"
          />
        </Widget>
      </BCol>

      <!-- 资源热度榜 -->
      <BCol
        xs="12"
        lg="7"
        class="d-flex"
      >
        <Widget
          class="w-100 h-100 mb-0"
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

// 全局资源筛选：只影响资源榜单与环形图，统计卡保持全平台口径
const displayedRows = computed(() =>
  filterSelected.value.length
    ? rows.value.filter((r) => filterSelected.value.includes(r.thread_id))
    : rows.value,
)

const statCards = computed(() => [
  { title: '采集总量', value: summary.value.total_resources, sub: `${summary.value.fresh_resources} 个资源新鲜`, subLabel: 'TTL < 24h', icon: 'la-music text-success' },
  { title: '评论总量', value: summary.value.total_comments, sub: `${summary.value.stale_resources} 个资源待重采`, subLabel: 'TTL 过期', icon: 'la-comment text-success' },
  { title: '点赞总量', value: summary.value.total_likes.toLocaleString(), sub: '跨歌单/歌曲累计', subLabel: 'comment 表', icon: 'la-heart text-danger' },
  { title: '收录用户', value: summary.value.total_users, sub: '昵称脱敏入库', subLabel: 'user 表', icon: 'la-users text-info' },
])

// 歌单/歌曲归属配色：按 thread_id 稳定取色（与回复树页一致）
const THREAD_COLORS = ['#3979f6', '#9d5ce6', '#e05a6d', '#2ea47a', '#da9734', '#3fb3e0', '#e38bb1']
function threadColor(tid: string): string {
  let h = 0
  for (const ch of tid) h = (h * 31 + ch.charCodeAt(0)) % 997
  return THREAD_COLORS[h % THREAD_COLORS.length]
}

// 热度趋势跟随顶部全局资源筛选：选中几个资源就画几条折线，未选则显示全部
const trendMap = ref<Record<string, { dates: string[]; heat: number[] }>>({})
const trendResources = computed(() =>
  filterSelected.value.length ? filterSelected.value : rows.value.map((r) => r.thread_id),
)

async function fetchTrends() {
  const ids = trendResources.value
  const results = await Promise.all(ids.map((id) => musicApi.trend(id)))
  const map: Record<string, { dates: string[]; heat: number[] }> = {}
  ids.forEach((id, i) => {
    map[id] = { dates: results[i].dates, heat: results[i].heat }
  })
  trendMap.value = map
}

const trendOption = computed(() => {
  const ids = Object.keys(trendMap.value)
  const dates = ids.length ? trendMap.value[ids[0]].dates : []
  return {
    tooltip: { trigger: 'axis' },
    legend: { type: 'scroll', top: 0 },
    grid: { left: 48, right: 56, top: 48, bottom: 32 },
    xAxis: { type: 'category', data: dates },
    yAxis: [{ type: 'value', name: '热度指数' }],
    series: ids.map((id) => ({
      name: rows.value.find((r) => r.thread_id === id)?.name ?? id,
      type: 'line',
      smooth: true,
      data: trendMap.value[id].heat,
      itemStyle: { color: threadColor(id) },
      lineStyle: { width: 2 },
    })),
  }
})

const donutOption = computed(() => ({
  tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
  // 图例 ≤8 个直接平铺全显示，超过 8 个才启用翻页式图例
  legend: { bottom: 0, type: displayedRows.value.length > 8 ? 'scroll' : 'plain' },
  series: [{
    type: 'pie',
    radius: ['40%', '62%'],
    center: ['50%', '42%'],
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
  await fetchTrends()
})

// 全局资源筛选变化 → 趋势图重新按选中资源集合拉取
watch(filterSelected, fetchTrends)
</script>

<style src="../../styles/Dashboard.scss" lang="scss" />
