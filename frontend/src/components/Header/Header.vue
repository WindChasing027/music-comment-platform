<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useLayoutStore } from '@/store/layout'
import { useAuthStore } from '@/store/auth'
import ResourceFilter from './ResourceFilter.vue'
import config from '@/config'
import avatarImage from '@/assets/people/a5.jpg'

const route = useRoute()
const layoutStore = useLayoutStore()
const authStore = useAuthStore()

const user = computed(() => authStore.user)

const sidebarClose = computed(() => layoutStore.sidebarStatic)

const firstUserLetter = computed(() => {
  return (user.value?.name || user.value?.email || 'P')[0].toUpperCase()
})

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
      <BNavItemDropdown
        right
        menu-class="py-0"
      >
        <template #button-content>
          <span class="avatar rounded-circle thumb-sm float-start me-2">
            <img
              v-if="user?.avatar || user?.email === config.auth.email"
              class="rounded-circle"
              :src="user?.avatar || avatarImage"
              :alt="user?.name || 'avatar'"
            />
            <span v-else>{{ firstUserLetter }}</span>
          </span>
          <span class="small">{{ user?.name || 'Admin' }}</span>
        </template>
        <BDropdownItem to="/app/profile">
          <i class="fa-regular fa-user me-2" /> 用户基本信息
        </BDropdownItem>
      </BNavItemDropdown>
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
