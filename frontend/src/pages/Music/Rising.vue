<template>
  <div class="dashboard-page">
    <h1 class="page-title">
      蹿升热评榜 <small>拉链表 SCD Type 2 · 点赞增速</small>
    </h1>
    <BRow>
      <!-- 增速柱状图 -->
      <BCol
        xs="12"
        lg="5"
      >
        <Widget
          title="<h5>点赞增速 <span class='fw-semi-bold'>Top 8</span></h5>"
          custom-header
          close
        >
          <VChart
            :option="barOption"
            autoresize
            style="height: 360px"
          />
        </Widget>
      </BCol>

      <!-- 榜单 -->
      <BCol
        xs="12"
        lg="7"
      >
        <Widget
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
                  <th>快照时间</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="(row, idx) in rows"
                  :key="row.comment_id"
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
                  <td>
                    <BBadge :variant="row.thread_id.startsWith('A_PL') ? 'info' : 'primary'">
                      {{ row.resource_name ?? threadName(row.thread_id) }}
                    </BBadge>
                  </td>
                  <td class="text-muted small">
                    {{ row.snap_time }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </Widget>
      </BCol>
    </BRow>

    <BRow>
      <BCol xs="12">
        <Widget
          title="<h5>设计 <span class='fw-semi-bold'>原理</span></h5>"
          custom-header
        >
          <p class="text-muted mb-2">
            点赞数是<b>"会变的事实"</b>：每次重采时若点赞数变化，旧快照关账（valid_to / is_current=0）、新快照开账。
            由此获得静态表不可能有的分析维度——<b>点赞增速</b>与<b>发酵速度</b>。定时重采脚本每天 1–2 次，连跑攒数据。
          </p>
          <SqlSnippet :sql="sql" />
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

const sql = `-- 拉链表翻账（采集端）
UPDATE comment_snapshot SET valid_to = :now, is_current = 0
WHERE comment_id = :id AND is_current = 1;
INSERT INTO comment_snapshot (comment_id, liked_count, valid_from, is_current, crawled_at)
VALUES (:id, :liked, :now, 1, :now);

-- 蹿升榜（视图 v_rising_comments：LAG 窗口函数）
WITH pairs AS (
  SELECT comment_id, liked_count, valid_from,
         LAG(liked_count) OVER w AS prev_liked,
         LAG(valid_from)  OVER w AS prev_from, is_current
  FROM comment_snapshot
  WINDOW w AS (PARTITION BY comment_id ORDER BY valid_from)
)
SELECT c.user_nickname, c.content,
       liked_count - prev_liked AS likes_gained,
       (liked_count - prev_liked) / GREATEST(
         TIMESTAMPDIFF(HOUR, prev_from, valid_from), 1) AS likes_per_hour
FROM pairs p JOIN comment c ON c.comment_id = p.comment_id
WHERE p.is_current = 1 AND p.prev_liked IS NOT NULL
ORDER BY likes_per_hour DESC LIMIT 10;`
</script>

<style src="../../styles/Dashboard.scss" lang="scss" />
