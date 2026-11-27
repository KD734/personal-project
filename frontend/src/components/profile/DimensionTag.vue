<script setup>
const props = defineProps({
  value: String,
  variant: { type: String, default: 'default' }, // default, level, interest, error, pace
})
</script>

<template>
  <span class="dim-tag" :class="[`tag-${variant}`, { empty: !value || value === '待探索' || value === '待积累' }]">
    {{ value || '待探索' }}
  </span>
</template>

<style scoped>
.dim-tag {
  font-size: 11px;
  padding: 3px 8px;
  border: 1px solid var(--border-color);
  border-radius: 0;
  color: var(--text-muted);
  background: transparent;
  letter-spacing: 0.04em;
  white-space: normal;
  overflow-wrap: anywhere;
  max-width: 100%;
}

.tag-level {
  color: var(--text-primary);
}

.empty {
  opacity: 0.5;
  font-style: italic;
}
</style>
