<script setup lang="ts">
import { computed } from 'vue'
import type { PluginPanelFields as Fields, PluginPanelValue as Value } from '@auto-mas/host'
import type { SelectOption as Option } from '../../shared/types'
import FieldInput from './FieldInput.vue'
import { seriesOptions, stageCodes } from './stage'

const props = defineProps<{
  values: Fields
  options: Option[]
  readonly?: boolean
  maxSeries?: number
  t: (key: string) => string
}>()
defineEmits<{ change: [field: string, value: Value] }>()

const series = computed(() =>
  seriesOptions(props.maxSeries ?? 0, props.t('seriesAuto'), props.t('notSwitch'))
)
</script>

<template>
  <a-row :gutter="[16, 0]">
    <a-col :xs="24" :sm="12" :lg="8">
      <FieldInput
        :label="t('MedicineNumb')"
        :value="values.MedicineNumb"
        :min="0"
        :max="9999"
        :readonly="readonly"
        @change="$emit('change', 'MedicineNumb', $event)"
      />
    </a-col>
    <a-col :xs="24" :sm="12" :lg="8">
      <FieldInput
        :label="t('SeriesNumb')"
        :value="values.SeriesNumb"
        :options="series"
        :readonly="readonly || maxSeries === undefined"
        @change="$emit('change', 'SeriesNumb', $event)"
      />
    </a-col>
    <a-col v-for="field in stageCodes" :key="field" :xs="24" :sm="12" :lg="8">
      <FieldInput
        :label="t(field)"
        :value="values[field]"
        :autocomplete-options="options"
        :readonly="readonly"
        @change="$emit('change', field, String($event).trim() || '-')"
      />
    </a-col>
  </a-row>
</template>
