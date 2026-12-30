<script setup lang="ts">
interface PagerProps {
  pageSize?: number
  showTotal?: boolean
}

const props = withDefaults(defineProps<PagerProps>(), {
  pageSize: 50,
  showTotal: true,
})
</script>

<template>
  <slot :page-size="props.pageSize" :show-total="props.showTotal" />
</template>
