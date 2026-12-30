// 课设后端：Flask 监听 5000，dev 走 vite 代理 /api → http://localhost:5000
const baseURLApi = "/api"

export const themeColors = [
  ['dark', '#333964'],
  ['light', '#0A0417'],
  ['sea', '#4A4657'],
  ['sky', '#3A3847'],
  ['rain', '#3846AA'],
  ['middle', '#3390C3'],
] as const

export type ThemeColor = typeof themeColors[number][0]

export default {
  baseURLApi,
  themeColors,
}
