<template>
  <div class="dashboard-page">
    <h1 class="page-title">
      搜索历史 <small>本地缓存优先 · TTL 新鲜度</small>
    </h1>
    <BRow>
      <BCol
        xs="12"
        lg="7"
      >
        <Widget
          title="<h5>历史 <span class='fw-semi-bold'>记录</span></h5>"
          body-class="widget-table-overflow"
          custom-header
        >
          <div class="table-responsive">
            <table class="table table-lg mb-0 requests-table">
              <thead>
                <tr class="text-muted">
                  <th>目标</th>
                  <th>类型</th>
                  <th>最近搜索</th>
                  <th>最近采集</th>
                  <th>缓存状态</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="h in history"
                  :key="h.id"
                >
                  <td class="fw-semi-bold">
                    {{ h.name ?? h.keyword }}
                  </td>
                  <td>
                    <BBadge :variant="h.target_type === 'playlist' ? 'info' : h.target_type === 'song' ? 'primary' : 'secondary'">
                      {{ h.target_type }}
                    </BBadge>
                  </td>
                  <td class="text-muted small">
                    {{ h.searched_at }}
                  </td>
                  <td class="text-muted small">
                    {{ h.last_crawled_at ?? '从未采集' }}
                  </td>
                  <td>
                    <BBadge :variant="h.is_fresh ? 'success' : 'danger'">
                      {{ h.is_fresh ? '新鲜 TTL<24h' : '已过期' }}
                    </BBadge>
                  </td>
                  <td>
                    <BButton
                      size="sm"
                      :variant="h.is_fresh ? 'success' : 'warning'"
                      class="p-1 px-3 btn-xs"
                      @click="hit = h"
                    >
                      {{ h.is_fresh ? '读库' : '增量采集' }}
                    </BButton>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </Widget>

        <!-- 命中流程演示 -->
        <Widget
          v-if="hit"
          class="mt-xlg"
          :title="`<h5>查询流程 <span class='fw-semi-bold'>· ${hit.name ?? hit.keyword}</span></h5>`"
          custom-header
          close
          @close="hit = null"
        >
          <BAlert
            :variant="hit.is_fresh ? 'success' : 'warning'"
            :model-value="true"
          >
            <p class="mb-1">
              <b>Step 1</b> — search_history 插入本次搜索行为（外键指向内容，不冗余存储，保持范式）
            </p>
            <p class="mb-1">
              <b>Step 2</b> — 判断新鲜度：<code>{{ hit.is_fresh ? 'last_crawled_at ≥ NOW() - INTERVAL 24 HOUR → is_fresh' : 'last_crawled_at 距今超过 24h → 过期' }}</code>
            </p>
            <p
              v-if="hit.is_fresh"
              class="mb-0"
            >
              <b>Step 3</b> — 命中缓存：直接读本地 comment 表（走 idx_thread_time 索引），<b>不调 API</b> ✔
            </p>
            <p
              v-else
              class="mb-0"
            >
              <b>Step 4</b> — 过期：创建 incremental 采集任务 → 游标断点续采 → 更新 last_crawled_at
            </p>
          </BAlert>
        </Widget>
      </BCol>

      <BCol
        xs="12"
        lg="5"
      >
        <Widget
          title="<h5>设计 <span class='fw-semi-bold'>要点</span></h5>"
          custom-header
        >
          <ul class="text-muted ps-3 mb-3">
            <li>快照存储在 <code>playlist</code>/<code>song</code> 本表，历史表只存"谁在何时搜了什么"</li>
            <li>24h TTL：新鲜 → 纯读库零 API 成本；过期 → 才触发采集任务</li>
            <li>入库全部 <code>ON DUPLICATE KEY UPDATE</code> 幂等，重复采集不产生脏数据</li>
          </ul>
          <SqlSnippet
            :sql="sql"
            label="TTL 判断与命中 SQL"
          />
        </Widget>
      </BCol>
    </BRow>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import Widget from '@/components/Widget/Widget.vue'
import SqlSnippet from '@/components/SqlSnippet/SqlSnippet.vue'
import { musicApi } from '@/api/music'
import * as mock from './mock'

interface HistoryRow {
  id: number
  target_type: 'playlist' | 'song' | 'keyword'
  target_id: number | null
  keyword: string | null
  name: string | null
  searched_at: string
  last_crawled_at: string | null
  is_fresh: boolean
}

const history = ref<HistoryRow[]>(mock.searchHistory)
const hit = ref<HistoryRow | null>(null)

const sql = `-- Step1 记录搜索
INSERT INTO search_history (user_id, target_type, target_id) VALUES (1, 'playlist', 2933222749);

-- Step2 新鲜度判断
SELECT playlist_id, name, last_crawled_at,
       (last_crawled_at >= NOW() - INTERVAL 24 HOUR) AS is_fresh
FROM playlist WHERE playlist_id = 2933222749;

-- Step3 新鲜 → 直接读本地库（不调 API）
SELECT comment_id, user_nickname, content, liked_count, comment_time, is_hot
FROM comment WHERE thread_id = 'A_PL_0_2933222749'
ORDER BY comment_time DESC LIMIT 20;

-- Step4 过期 → 应用层建 crawl_task(task_type='incremental') → 采集 → 更新快照;`

onMounted(async () => {
  history.value = await musicApi.searchHistory()
})
</script>

<style src="../../styles/Dashboard.scss" lang="scss" />
