<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useLayoutStore } from '@/store/layout'
import { useAuthStore } from '@/store/auth'
import ResourceFilter from './ResourceFilter.vue'

const route = useRoute()
const layoutStore = useLayoutStore()
const authStore = useAuthStore()

const sidebarClose = computed(() => layoutStore.sidebarStatic)

function switchSidebarMethod() {
  if (!sidebarClose.value) {
    layoutStore.toggleSidebar()
    layoutStore.changeSidebarActive(null)
  } else {
    layoutStore.toggleSidebar()
    const paths = route.fullPath.split('/')
    paths.pop()
    layoutStore.changeSidebarActive(paths.join('/') as unknown as number)
  }
}

function logoutUser() {
  authStore.logoutUser()
}
</script>

<template>
  <BNavbar
    toggleable="md"
    class="app-header d-print-none"
  >
    <BNavbarNav class="navbar-nav-mobile ms-auto">
      <ResourceFilter />
      <BNavItem
        class="d-md-down-none"
        @click="logoutUser"
      >
        <i class="fa fa-power-off px-1" />
      </BNavItem>
      <BNavItem
        class="d-md-none"
        @click="switchSidebarMethod"
      >
        <i class="fa fa-bars px-1" />
      </BNavItem>
    </BNavbarNav>
  </BNavbar>
</template>

<style src="./Header.scss" lang="scss" />
