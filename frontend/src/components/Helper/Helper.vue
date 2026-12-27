<script setup lang="ts">
import { computed } from 'vue'
import { useLayoutStore, LayoutComponents } from '@/store/layout'
import { themeColors } from '@/config'
import Colorpicker from '../Colorpicker/Colorpicker.vue'

const layoutStore = useLayoutStore()

const helperOpened = computed(() => layoutStore.helperOpened)
const sidebarColorName = computed(() => layoutStore.sidebarColorName)

const appConfig = {
  themeColors
}

function toggleHelper(opened: boolean) {
  layoutStore.toggleHelper(opened)
}

function updateLayoutComponentColor(event: { component: string; color: readonly [string, string] }) {
  layoutStore.updateLayoutComponentColor({
    component: LayoutComponents.NAVBAR,
    color: event.color
  })
}
</script>

<template>
  <div :class="{ 'theme-helper': true, 'theme-helper-opened': helperOpened }">
    <div
      id="v-step-3"
      class="theme-helper-toggler"
      @click="toggleHelper(!helperOpened)"
    >
      <div class="theme-helper-spinner bg-primary text-white">
        <i class="la la-cog" />
        <i class="la la-cog fs-smaller" />
      </div>
    </div>
    <section class="widget theme-helper-content">
      <div class="widget-body mt-3">
        <h3 class="mb-3">
          主题设置
        </h3>
        <div class="theme-settings">
          <h5 id="v-step-7">
            主题颜色
          </h5>
          <Colorpicker
            :colors="appConfig.themeColors"
            :active-color="sidebarColorName"
            @change="updateLayoutComponentColor({ component: 'layoutComponent', color: $event })"
          />
        </div>
      </div>
    </section>
  </div>
</template>

<style src="./Helper.scss" lang="scss" />
