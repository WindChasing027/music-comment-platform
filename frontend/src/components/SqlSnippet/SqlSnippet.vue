<template>
  <details class="sql-snippet" :open="defaultOpen">
    <summary>
      <i class="la la-database me-1" />{{ label }}
    </summary>
    <pre class="mb-0"><code>{{ sql }}</code></pre>
  </details>
</template>

<script setup lang="ts">
withDefaults(defineProps<{
  sql: string
  label?: string
  defaultOpen?: boolean
}>(), {
  label: '对应 SQL',
  defaultOpen: false,
})
</script>

<style lang="scss" scoped>
.sql-snippet {
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 6px;
  overflow: hidden;
  font-size: 0.8rem;

  summary {
    padding: 0.5rem 0.75rem;
    cursor: pointer;
    user-select: none;
    background: rgba(255, 255, 255, 0.04);
    color: inherit;
    font-weight: 600;
  }

  pre {
    padding: 0.75rem;
    margin: 0;
    background: rgba(0, 0, 0, 0.35);
    overflow-x: auto;
    color: #b4b5bf;
    line-height: 1.5;
  }
}
</style>
