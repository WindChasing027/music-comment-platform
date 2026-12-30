<script setup lang="ts">
import { onMounted } from 'vue'
import { initAppearance } from '@/composables/useAppearance'

// 应用挂载后初始化外观（壁纸/透明度/字色）
onMounted(() => {
  initAppearance()
})
</script>

<template>
  <router-view />
</template>

<style src="./styles/theme.scss" lang="scss" />
