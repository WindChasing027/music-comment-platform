<template>
  <div class="dashboard-page">
    <h1 class="page-title">
      回复树 <small>自引用外键 · WITH RECURSIVE</small>
    </h1>
    <BRow>
      <!-- 树图 -->
      <BCol
        xs="12"
        lg="8"
      >
        <Widget
          title="<h5>楼中楼 <span class='fw-semi-bold'>完整回复树</span></h5>"
          custom-header
          close
        >
          <div class="d-flex align-items-center gap-3 mb-2">
            <span class="text-muted small">楼主：</span>
            <BFormSelect
              v-model="selectedRoot"
              size="sm"
              style="max-width: 360px"
              :options="rootOptions"
            />
            <span class="text-muted small">depth = {{ maxDepth }}，节点 {{ nodeCount }} 个（递归保险丝 depth&lt;20 防环）</span>
          </div>
          <BAlert
            v-if="nodeCount <= 1"
            :model-value="true"
            variant="warning"
            class="small py-2 mb-2"
          >
            <small>
              当前采集通道（公开 API）未返回楼中楼结构字段，暂无回复链。
              使用 MUSIC_U 凭证走 weapi 楼层接口后，此树会自动展开。
            </small>
          </BAlert>
          <VChart
            :option="treeOption"
            autoresize
            style="height: 480px"
          />
        </Widget>
      </BCol>

      <!-- 侧栏 -->
      <BCol
        xs="12"
        lg="4"
      >
        <Widget
          title="<h5>引发讨论 <span class='fw-semi-bold'>最多的评论</span></h5>"
          custom-header
          close
        >
          <div class="table-responsive">
            <table class="table table-sm mb-0">
              <thead>
                <tr class="text-muted">
                  <th>评论</th>
                  <th>回复数</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="row in replyHot"
                  :key="row.comment_id"
                >
                  <td style="max-width: 200px">
                    <span class="fw-semi-bold">{{ row.user_nickname }}：</span>
                    <span class="text-muted small">{{ row.content_preview }}</span>
                  </td>
                  <td>
                    <BBadge variant="info">{{ row.reply_total }}</BBadge>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </Widget>
        <Widget
          class="mt-xlg"
          title="<h5>设计 <span class='fw-semi-bold'>要点</span></h5>"
          custom-header
        >
          <ul class="text-muted ps-3 mb-3">
            <li><code>reply_to_id</code> 自引用外键（beReplied / parentCommentId），楼中楼需单独建任务采楼层接口</li>
            <li><code>idx_reply(reply_to_id)</code> 索引支撑递归反查</li>
            <li>MySQL 8 <code>WITH RECURSIVE</code>，几乎没有课设用到的招牌特性</li>
          </ul>
          <SqlSnippet
            :sql="sql"
            label="递归 CTE SQL"
            default-open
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
import { musicApi, type ReplyNode } from '@/api/music'
import { useResourceFilterStore } from '@/store/resourceFilter'
import { storeToRefs } from 'pinia'
import * as mock from './mock'

setupEcharts()

const filterStore = useResourceFilterStore()
const { selected: filterSelected } = storeToRefs(filterStore)

const EMPTY_NODE: ReplyNode = {
  comment_id: 0, user_nickname: '—', content: '暂无数据', liked_count: 0, depth: 0, children: [],
}

const tree = ref<ReplyNode>(EMPTY_NODE)
const replyHot = ref(mock.replyHot)
const selectedRoot = ref<number>(0)

// 根评论下拉：优先用后端真实数据（被回复 Top → 点赞 Top，跟随全局资源筛选）
async function fetchReplyHot() {
  replyHot.value = await musicApi.replyHot(filterSelected.value)
}

onMounted(() => {
  filterStore.loadOptions()
  fetchReplyHot()
})

watch(filterSelected, fetchReplyHot)

// 根评论下拉：优先用后端真实数据（被回复 Top → 点赞 Top）
const rootOptions = computed(() =>
  replyHot.value.map((r) => ({
    value: r.comment_id,
    label: `${r.user_nickname}：${r.content_preview.slice(0, 12)}…`,
  })),
)

function maxDepthOf(n: ReplyNode): number {
  return n.children.length ? 1 + Math.max(...n.children.map(maxDepthOf)) : 0
}
function countNodes(n: ReplyNode): number {
  return 1 + n.children.reduce((s, c) => s + countNodes(c), 0)
}

const maxDepth = computed(() => maxDepthOf(tree.value))
const nodeCount = computed(() => countNodes(tree.value))

function toEchartsNode(n: ReplyNode): Record<string, unknown> {
  return {
    name: n.user_nickname,
    value: n.content,
    depth: n.depth,
    liked: n.liked_count,
    itemStyle: { color: n.depth === 0 ? '#3979f6' : n.depth === 1 ? '#47822B' : '#da9734' },
    label: { formatter: `{a|${n.user_nickname}}\n{b|${n.content.slice(0, 14)}${n.content.length > 14 ? '…' : ''}}`, rich: { a: { fontWeight: 'bold', fontSize: 12 }, b: { fontSize: 10, color: '#999' } } },
    children: n.children.map(toEchartsNode),
  }
}

const treeOption = computed(() => ({
  tooltip: {
    trigger: 'item',
    formatter: (p: any) => `${p.data.name}<br/>${p.data.value}<br/><b>赞 ${p.data.liked}</b> · 第 ${p.data.depth} 层`,
  },
  series: [{
    type: 'tree',
    data: [toEchartsNode(tree.value)],
    orient: 'LR',
    left: '8%',
    right: '22%',
    top: '4%',
    bottom: '4%',
    symbol: 'circle',
    symbolSize: 14,
    expandAndCollapse: true,
    initialTreeDepth: 3,
    lineStyle: { width: 1.5, curveness: 0.4, color: '#556' },
    label: { position: 'top', distance: 8 },
    leaves: { label: { position: 'right', align: 'left' } },
  }],
}))

const sql = `WITH RECURSIVE reply_tree AS (
    -- 锚点：楼主评论
    SELECT comment_id, reply_to_id, user_nickname, content, 0 AS depth
    FROM comment
    WHERE comment_id = :root_id
    UNION ALL
    -- 递归：所有直接回复树内评论的楼层
    SELECT c.comment_id, c.reply_to_id, c.user_nickname, c.content, t.depth + 1
    FROM comment c
    JOIN reply_tree t ON c.reply_to_id = t.comment_id
    WHERE t.depth < 20          -- 防环保险丝
)
SELECT depth, comment_id, user_nickname, LEFT(content, 50)
FROM reply_tree
ORDER BY depth, comment_id;`

onMounted(async () => {
  await fetchReplyHot()
  if (replyHot.value.length) {
    selectedRoot.value = replyHot.value[0].comment_id
    tree.value = await musicApi.replyTree(selectedRoot.value)
  }
})

watch(selectedRoot, async (id) => {
  if (id) {
    tree.value = await musicApi.replyTree(id)
  }
})

// 筛选变化后若当前根评论不在列表里，自动切到新的第一条
watch(filterSelected, async () => {
  if (replyHot.value.length && !replyHot.value.some((r) => r.comment_id === selectedRoot.value)) {
    selectedRoot.value = replyHot.value[0].comment_id
    tree.value = await musicApi.replyTree(selectedRoot.value)
  }
})
</script>

<style src="../../styles/Dashboard.scss" lang="scss" />
