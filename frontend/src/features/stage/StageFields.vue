<script setup lang="ts">
import { computed } from 'vue'
import type { PluginPanelFields as Fields, PluginPanelValue as Value } from '@auto-mas/host'
import type { SelectOption as Option } from '../../shared/types'
import FieldInput from './FieldInput.vue'
import { stageCodes } from './stage'

const props = defineProps<{
  values: Fields
  options: Option[]
  readonly?: boolean
  t: (key: string) => string
}>()
defineEmits<{ change: [field: string, value: Value] }>()

// 与 MAA 原生下拉一致：0 显示 AUTO（自动识别倍率），-1 为不改动游戏内倍率，1~10 为指定倍率。
const series = computed(() => [
  { value: '0', label: props.t('seriesAuto') },
  ...['10', '9', '8', '7', '6', '5', '4', '3', '2', '1'].map(value => ({
    label: value,
    value,
  })),
  { value: '-1', label: props.t('notSwitch') },
])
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
        :readonly="readonly"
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
