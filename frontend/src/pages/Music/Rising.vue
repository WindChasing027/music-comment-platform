<template>
  <div class="dashboard-page">
    <h1 class="page-title">
      蹿升热评榜 <small>拉链表 SCD Type 2 · 点赞增速</small>
    </h1>
    <!-- 增速柱状图 -->
    <Widget
      title="<h5>点赞增速 <span class='fw-semi-bold'>Top 20</span></h5>"
      custom-header
      close
    >
      <VChart
        :option="barOption"
        autoresize
        style="height: 520px"
      />
    </Widget>

    <!-- 榜单 -->
    <Widget
      class="mt-xlg"
      title="<h5>正在 <span class='fw-semi-bold'>发酵的热评</span></h5>"
      body-class="widget-table-overflow"
      custom-header
    >
      <div class="d-flex align-items-center gap-2 px-2 pt-2">
        <span class="text-muted small">数据来源：</span>
        <BFormSelect
          v-model="source"
          size="sm"
          style="max-width: 180px"
          :options="[
            { value: 'all', text: '统一查看' },
            { value: 'auto', text: '自动采集（定时）' },
            { value: 'manual', text: '手动采集' },
          ]"
        />
        <small class="text-muted">按拉链快照批次的采集来源过滤</small>
      </div>
      <div class="table-responsive">
        <table class="table table-lg mb-0 requests-table">
          <thead>
            <tr class="text-muted">
              <th>#</th>
              <th>用户</th>
              <th>评论内容</th>
              <th>点赞变化</th>
              <th>增速/小时</th>
              <th>资源</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="(row, idx) in rows"
              :key="row.comment_id"
              :style="{ backgroundColor: threadColor(row.thread_id) + '1f' }"
            >
              <td>
                <span
                  class="fw-semi-bold"
                  :class="idx < 3 ? 'text-warning' : 'text-muted'"
                >{{ idx + 1 }}</span>
              </td>
              <td class="text-nowrap">
                <span class="fw-semi-bold">{{ row.user_nickname }}</span>
              </td>
              <td style="max-width: 220px">
                <span class="text-muted">{{ row.content }}</span>
              </td>
              <td class="text-nowrap">
                <span class="text-muted">{{ row.prev_liked }}</span>
                <i class="la la-arrow-right mx-1 text-success rotate-315" />
                <span class="fw-semi-bold">{{ row.cur_liked }}</span>
                <BBadge
                  variant="success"
                  class="ms-1"
                >+{{ row.likes_gained }}</BBadge>
              </td>
              <td>
                <span class="fw-semi-bold">{{ row.likes_per_hour }}</span>
              </td>
              <td class="text-nowrap">
                <span
                  class="d-inline-block me-1 align-middle"
                  :style="{ width: '8px', height: '8px', borderRadius: '50%', backgroundColor: threadColor(row.thread_id) }"
                />
                <span class="text-muted small">{{ row.resource_name ?? threadName(row.thread_id) }}</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </Widget>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import Widget from '@/components/Widget/Widget.vue'
import VChart from 'vue-echarts'
import { setupEcharts } from './echartsSetup'
import { musicApi, type RisingRow } from '@/api/music'
import { useResourceFilterStore } from '@/store/resourceFilter'
import { storeToRefs } from 'pinia'
import * as mock from './mock'
import { threads } from './mock'

setupEcharts()

const filterStore = useResourceFilterStore()
const { selected: filterSelected } = storeToRefs(filterStore)

const rows = ref<RisingRow[]>(mock.rising)
const source = ref<'all' | 'auto' | 'manual'>('all')

function threadName(threadId: string): string {
  return threads.find((t) => t.threadId === threadId)?.name ?? threadId
}

// 歌单/歌曲归属配色：按 thread_id 稳定取色，区分不同资源（与回复树页一致）
const THREAD_COLORS = ['#3979f6', '#9d5ce6', '#e05a6d', '#2ea47a', '#da9734', '#3fb3e0', '#e38bb1']
function threadColor(tid: string): string {
  let h = 0
  for (const ch of tid) h = (h * 31 + ch.charCodeAt(0)) % 997
  return THREAD_COLORS[h % THREAD_COLORS.length]
}

async function fetchRows() {
  rows.value = await musicApi.rising(source.value, filterSelected.value)
}

onMounted(() => {
  filterStore.loadOptions()
  fetchRows()
})

watch(source, fetchRows)
watch(filterSelected, fetchRows)

const barOption = computed(() => ({
  tooltip: { trigger: 'axis' },
  grid: { left: 130, right: 32, top: 16, bottom: 32 },
  xAxis: { type: 'value', name: '点赞/小时' },
  yAxis: {
    type: 'category',
    inverse: true,
    data: rows.value.map((r) => r.user_nickname),
  },
  series: [{
    type: 'bar',
    data: rows.value.map((r) => r.likes_per_hour),
    itemStyle: { color: '#47822B' },
    barWidth: 14,
    label: { show: true, position: 'right' },
  }],
}))
</script>

<style src="../../styles/Dashboard.scss" lang="scss" />
