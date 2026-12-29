/**
 * SQL 运行日志控制台的全局状态（单例）
 * Layout 用它给内容区留出底部空间，侧边栏用它显示入口与计数。
 * 展开状态持久化到 localStorage，首次进入默认展开。
 */
import { ref, watch } from 'vue'

const STORAGE_KEY = 'sql-console-open'
const saved = typeof localStorage === 'undefined' ? null : localStorage.getItem(STORAGE_KEY)

const open = ref(saved === null ? true : saved === '1')
const liveTotal = ref(0)
const qps = ref(0)
const connected = ref(false)

watch(open, (value) => {
  try {
    localStorage.setItem(STORAGE_KEY, value ? '1' : '0')
  } catch {
    /* 隐私模式下忽略 */
  }
})

export function useSqlConsole() {
  const toggle = () => {
    open.value = !open.value
  }
  const setOpen = (value: boolean) => {
    open.value = value
  }
  return { open, liveTotal, qps, connected, toggle, setOpen }
}
