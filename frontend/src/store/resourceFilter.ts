import { defineStore } from 'pinia'
import { ref, watch } from 'vue'
import { musicApi } from '@/api/music'
import * as mock from '@/pages/Music/mock'

export interface ResourceOption {
  value: string
  label: string
  resource_type: 'playlist' | 'song'
}

const STORAGE_KEY = 'resourceFilter.selected'

export const useResourceFilterStore = defineStore('resourceFilter', () => {
  /** 全局选中的资源（thread_id 列表），空数组 = 全部资源 */
  const selected = ref<string[]>(JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]'))
  const options = ref<ResourceOption[]>(mock.overview.map((o) => ({
    value: o.thread_id,
    label: o.name,
    resource_type: o.resource_type,
  })))
  const optionsLoaded = ref(false)

  async function loadOptions(force = false) {
    if (optionsLoaded.value && !force) return
    try {
      const res = await musicApi.overview()
      options.value = res.rows.map((o) => ({
        value: o.thread_id,
        label: o.name,
        resource_type: o.resource_type as 'playlist' | 'song',
      }))
      // 清掉已失效的选中项
      selected.value = selected.value.filter((id) => options.value.some((o) => o.value === id))
    } catch {
      // 保留 mock 选项
    } finally {
      optionsLoaded.value = true
    }
  }

  function setSelected(ids: string[]) {
    selected.value = [...ids]
  }

  function toggle(id: string) {
    selected.value = selected.value.includes(id)
      ? selected.value.filter((v) => v !== id)
      : [...selected.value, id]
  }

  function clear() {
    selected.value = []
  }

  function selectAll() {
    selected.value = options.value.map((o) => o.value)
  }

  watch(selected, (ids) => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(ids))
  })

  return {
    selected,
    options,
    optionsLoaded,
    loadOptions,
    setSelected,
    toggle,
    clear,
    selectAll,
  }
})
