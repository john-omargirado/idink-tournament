<script setup lang="ts">
import { computed } from 'vue'
import type { DrawPool } from '../../api/drawApi'
import { t } from '@/i18n'

const props = defineProps<{
  pool: DrawPool
  highlighted: boolean
  adjusting: boolean
  selectedPairId: number | null
}>()

const emit = defineEmits<{
  (e: 'pick-pair', poolKey: string, pairId: number): void
  (e: 'pick-pool', poolKey: string): void
}>()

const emptySlots = computed(() => Math.max(0, props.pool.size - props.pool.members.length))
</script>

<template>
  <section
    class="card transition-colors"
    :class="[
      highlighted ? 'card-highlight' : '',
      adjusting ? 'cursor-pointer' : '',
    ]"
    @click="adjusting && emit('pick-pool', pool.key)"
  >
    <header class="mb-3 flex items-baseline justify-between gap-2">
      <h2 class="text-lg font-semibold">{{ pool.name }}</h2>
      <p class="text-sm opacity-70">
        {{ t('draw.pool.count', { count: pool.members.length, size: pool.size }) }}
      </p>
    </header>

    <ul class="space-y-2">
      <li v-for="pair in pool.members" :key="pair.id">
        <button
          v-if="adjusting"
          type="button"
          class="btn w-full justify-start text-left"
          :class="
            selectedPairId === pair.id
              ? 'btn-toggle'
              : 'btn-outline'
          "
          :aria-pressed="selectedPairId === pair.id"
          @click.stop="emit('pick-pair', pool.key, pair.id)"
        >
          {{ pair.name }}
        </button>
        <p v-else class="surface-muted rounded-lg px-3 py-2">{{ pair.name }}</p>
      </li>
      <li
        v-for="n in emptySlots"
        :key="`empty-${n}`"
        class="slot-empty"
        aria-hidden="true"
      >
        .
      </li>
    </ul>
  </section>
</template>
