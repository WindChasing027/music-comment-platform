<script setup lang="ts">
import { computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useLayoutStore } from '@/store/layout'
import NavLink from './NavLink/NavLink.vue'
import { sidebarIcons } from './icons'

const route = useRoute()
const layoutStore = useLayoutStore()

const sidebarOpened = computed(() => !layoutStore.sidebarStatic)
const activeItem = computed(() => layoutStore.sidebarActiveElement)
const sidebarPosition = computed(() => layoutStore.sidebarPosition)

function setActiveByRoute() {
  const paths = route.fullPath.split('/')
  paths.pop()
  layoutStore.changeSidebarActive(paths.join('/') as unknown as number)
}

onMounted(() => {
  setActiveByRoute()
})

watch(() => route.fullPath, () => {
  setActiveByRoute()
})
</script>

<template>
  <BCollapse
    id="sidebar-collapse"
    class="sidebar-collapse"
    :visible="sidebarOpened"
  >
    <nav :class="{ sidebar: true, 'sidebar-right': sidebarPosition === 'right' }">
      <header class="logo">
        <router-link to="/app">
          网易云 <span class="fw-bold">评论分析</span>
        </router-link>
      </header>

      <ul class="nav">
        <h5 class="navTitle groupTitle">
          数据洞察
        </h5>
        <NavLink
          :active-item="activeItem"
          header="分析总览"
          link="/app/main"
          :icon-svg="sidebarIcons.dashboard"
          index="main"
          :children-links="[
            { header: '总览热度榜', link: '/app/main/analytics' },
          ]"
        />
        <NavLink
          :active-item="activeItem"
          header="蹿升热评榜"
          link="/app/main/rising"
          :icon-svg="sidebarIcons.charts"
          index="rising"
          is-header
        />
        <NavLink
          :active-item="activeItem"
          header="回复树"
          link="/app/main/reply-tree"
          :icon-svg="sidebarIcons.uiElements"
          index="reply-tree"
          is-header
        />
        <NavLink
          :active-item="activeItem"
          header="IP 属地分布"
          link="/app/main/ip-map"
          :icon-svg="sidebarIcons.maps"
          index="ip-map"
          is-header
        />
        <h5 class="navTitle">
          用户与采集
        </h5>
        <NavLink
          :active-item="activeItem"
          header="采集任务管理"
          link="/app/crawl/tasks"
          :icon-svg="sidebarIcons.ecommerce"
          index="crawl-tasks"
          is-header
        />
        <NavLink
          :active-item="activeItem"
          header="搜索历史与缓存"
          link="/app/search-history"
          :icon-svg="sidebarIcons.extra"
          index="search-history"
          is-header
        />
      </ul>
    </nav>
  </BCollapse>
</template>

<style src="./Sidebar.scss" lang="scss" scoped />
