<template>
  <div class="dashboard-page">
    <h1 class="page-title">
      IP 属地分布 <small>生成列提取 · 省份地图</small>
    </h1>
    <BRow>
      <BCol
        xs="12"
        lg="8"
      >
        <Widget
          title="<h5>评论 <span class='fw-semi-bold'>来源省份</span></h5>"
          custom-header
          close
        >
          <div
            ref="chartdiv"
            class="ip-map"
          />
          <div class="d-flex align-items-center gap-2 mt-2 px-2">
            <span class="text-muted small">筛选资源：</span>
            <BFormSelect
              v-model="selectedThread"
              size="sm"
              style="max-width: 320px"
              :options="threadOptions"
            />
          </div>
        </Widget>
      </BCol>
      <BCol
        xs="12"
        lg="4"
      >
        <Widget
          title="<h5>Top 10 <span class='fw-semi-bold'>省份</span></h5>"
          body-class="widget-table-overflow"
          custom-header
          close
        >
          <div class="table-responsive">
            <table class="table table-sm mb-0">
              <thead>
                <tr class="text-muted">
                  <th>省份</th>
                  <th>评论量</th>
                  <th style="width: 40%">占比</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="row in top10"
                  :key="row.ip_location"
                >
                  <td class="fw-semi-bold">{{ row.ip_location }}</td>
                  <td>{{ row.comment_count }}</td>
                  <td>
                    <BProgress
                      style="height: 5px"
                      variant="primary"
                      :value="pct(row)"
                      :max="100"
                    />
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </Widget>
        <Widget
          class="mt-xlg"
          title="<h5>数据 <span class='fw-semi-bold'>口径说明</span></h5>"
          custom-header
        >
          <ul class="text-muted ps-3 mb-3 small">
            <li><code>ip_location</code> 是从 <code>raw_json</code> 提取的 STORED 生成列 + 索引，采集端零解析成本</li>
            <li>普通评论返回省份，<b>热评（hotComments）的属地字段为空串</b>——已过滤空值，属地图存在轻微偏样，答辩需说明</li>
            <li>港澳台按中国地区口径展示</li>
          </ul>
          <SqlSnippet
            :sql="sql"
            label="属地查询 SQL"
          />
        </Widget>
      </BCol>
    </BRow>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount, useTemplateRef, watch } from 'vue'
import Widget from '@/components/Widget/Widget.vue'
import SqlSnippet from '@/components/SqlSnippet/SqlSnippet.vue'
import * as am5 from '@amcharts/amcharts5'
import * as am5map from '@amcharts/amcharts5/map'
import am5geodata_chinaLow from '@amcharts/amcharts5-geodata/chinaLow'
import { musicApi } from '@/api/music'
import * as mock from './mock'

interface IpRow { thread_id: string; ip_location: string; comment_count: number }

const rows = ref<IpRow[]>(mock.ipDist)
// 空串 = 全部资源
const selectedThread = ref('')

const threadOptions = ref([
  { value: '', label: '全部资源' },
])

const top10 = computed(() =>
  [...rows.value].sort((a, b) => b.comment_count - a.comment_count).slice(0, 10),
)

function pct(row: IpRow): number {
  const max = top10.value[0]?.comment_count || 1
  return Math.round((row.comment_count / max) * 100)
}

// 中文名 → amcharts geodata 英文名
const nameMap: Record<string, string> = {
  广东: 'Guangdong', 江苏: 'Jiangsu', 浙江: 'Zhejiang', 四川: 'Sichuan', 山东: 'Shandong',
  河南: 'Henan', 湖南: 'Hunan', 湖北: 'Hubei', 北京: 'Beijing', 上海: 'Shanghai',
  福建: 'Fujian', 陕西: 'Shaanxi', 安徽: 'Anhui', 河北: 'Hebei', 重庆: 'Chongqing',
  辽宁: 'Liaoning', 江西: 'Jiangxi', 云南: 'Yunnan', 广西: 'Guangxi', 天津: 'Tianjin',
  贵州: 'Guizhou', 山西: 'Shanxi', 黑龙江: 'Heilongjiang', 吉林: 'Jilin', 内蒙古: 'Nei Mongol',
  甘肃: 'Gansu', 新疆: 'Xinjiang', 海南: 'Hainan', 宁夏: 'Ningxia', 青海: 'Qinghai',
  西藏: 'Xizang', 香港: 'Hong Kong', 台湾: 'Taiwan', 澳门: 'Macau',
}

const chartdiv = useTemplateRef<HTMLDivElement>('chartdiv')
let root: ReturnType<typeof am5.Root.new> | null = null
let polygonSeries: any = null

function renderMap() {
  if (!chartdiv.value) return
  disposeMap()
  root = am5.Root.new(chartdiv.value)

  const chart = root.container.children.push(
    am5map.MapChart.new(root, {
      projection: am5map.geoMercator(),
      panX: 'rotateX',
      panY: 'translateY',
    }),
  )

  polygonSeries = chart.series.push(
    am5map.MapPolygonSeries.new(root, {
      geoJSON: am5geodata_chinaLow,
    }),
  )

  const maxVal = Math.max(...rows.value.map((r) => r.comment_count), 1)
  polygonSeries.mapPolygons.template.setAll({
    tooltipText: '{name}: {value}',
    stroke: am5.color('#040620'),
    strokeOpacity: 0.6,
    templateField: 'polygonSettings',
  })

  // 数据绑定
  const data = rows.value.map((r) => ({
    id: provinceId(nameMap[r.ip_location]),
    name: r.ip_location,
    value: r.comment_count,
    polygonSettings: {
      fill: am5.color(colorFor(r.comment_count, maxVal)),
    },
  }))
  polygonSeries.data.setAll(data)

  chart.appear(1000, 100)
}

function colorFor(v: number, max: number): string {
  const t = v / max
  // 蓝色系由浅到深
  const r = Math.round(71 - t * 40)
  const g = Math.round(126 + (1 - t) * 30)
  const b = Math.round(246 - t * 10)
  return `rgb(${r},${g},${b})`
}

function provinceId(englishName?: string): string | undefined {
  if (!englishName) return undefined
  const feature = (am5geodata_chinaLow as any).features?.find(
    (f: any) => f.properties.name === englishName,
  )
  return feature?.id
}

function disposeMap() {
  if (root) {
    root.dispose()
    root = null
    polygonSeries = null
  }
}

onMounted(async () => {
  // 资源下拉选项来自真实总览数据
  try {
    const res = await musicApi.overview()
    threadOptions.value = [
      { value: '', label: '全部资源' },
      ...res.rows.map((o) => ({ value: o.thread_id, label: o.name })),
    ]
  } catch {
    threadOptions.value = [
      { value: '', label: '全部资源' },
      ...mock.overview.map((o) => ({ value: o.thread_id, label: o.name })),
    ]
  }
  rows.value = await musicApi.ipDist(selectedThread.value || undefined)
  renderMap()
})

onBeforeUnmount(disposeMap)

watch(selectedThread, async (id) => {
  rows.value = await musicApi.ipDist(id || undefined)
  renderMap()
})

const sql = `-- ip_location 是 STORED 生成列：JSON_UNQUOTE(JSON_EXTRACT(raw_json, '$.ipLocation.location'))
SELECT ip_location, COUNT(*) AS comment_count
FROM comment
WHERE thread_id = 'R_SO_4_1851652156'
  AND ip_location IS NOT NULL AND ip_location <> ''
GROUP BY ip_location
ORDER BY comment_count DESC;  -- 命中 idx_ip_location 生成列索引`
</script>

<style lang="scss" scoped>
.ip-map {
  width: 100%;
  height: 460px;
  min-width: 320px;
}
</style>
