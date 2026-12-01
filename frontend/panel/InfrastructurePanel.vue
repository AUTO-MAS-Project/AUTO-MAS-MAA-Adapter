<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ReloadOutlined, UploadOutlined } from '@ant-design/icons-vue'
import FieldInput from './FieldInput.vue'
import type { Editor, Option, Value } from './bridge'

const props = defineProps<{ editor: Editor }>()
const { config, target, disabled, t, request, update, report } = props.editor
const task = computed(() => config.value.Task ?? {})
const ids = () => ({ scriptId: target.value.scriptId!, userId: target.value.userId! })
const modes = computed(() =>
  ['Normal', 'Rotation', 'Custom'].map(value => ({ value, label: t(value) }))
)
const loading = ref(false)
const shifts = ref<Option[]>([])
const state = ref('')
const selected = ref(-1)

async function load() {
  const [result, current] = await Promise.all([
    request<{ data: Option[]; state: string }>('POST', '/user/combox/infrastructure', ids()),
    request<{ index: number }>('POST', '/user/infrastructure/plan-select/get', ids()),
  ])
  shifts.value = result.data
  state.value = result.state
  selected.value = current.index
}

async function run(operation: () => Promise<void>) {
  loading.value = true
  try {
    await operation()
  } catch (error) {
    report(error)
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  if (task.value.InfrastMode === 'Custom' && !state.value) void run(load)
})

function importPlan() {
  void run(async () => {
    const file = await props.editor.pickPath({
      mode: 'file',
      filters: [{ name: 'JSON', extensions: ['json'] }],
    })
    if (!file.path) return
    await request('POST', '/user/infrastructure', { ...ids(), jsonFile: file.path })
    await load()
  })
}

function select(value: unknown) {
  void run(async () => {
    const reply = await request<{ index: number }>('POST', '/user/infrastructure/plan-select', {
      ...ids(),
      index: Number(value),
    })
    selected.value = reply.index
  })
}

function changeMode(value: Value) {
  void update('Task', { InfrastMode: value })
  if (value === 'Custom') void run(load)
}
</script>

<template>
  <div class="maa-stack">
    <a-row :gutter="[16, 12]" align="middle">
      <a-col :xs="24" :md="12">
        <FieldInput
          :label="t('enabled')"
          :value="Boolean(task.IfInfrast)"
          :readonly="disabled"
          @change="update('Task', { IfInfrast: $event })"
        />
      </a-col>
      <a-col :xs="24" :md="12">
        <FieldInput
          :label="t('InfrastMode')"
          :value="task.InfrastMode ?? 'Normal'"
          :options="modes"
          :readonly="disabled"
          @change="changeMode"
        />
      </a-col>
    </a-row>

    <div v-if="task.InfrastMode === 'Custom'" class="maa-stack">
      <a-space wrap>
        <a-button :disabled="disabled || loading" :loading="loading" @click="importPlan">
          <template #icon><UploadOutlined /></template>
          {{ t('infrastructureImport') }}
        </a-button>
        <a-button :disabled="disabled || loading" :loading="loading" @click="run(load)">
          <template #icon><ReloadOutlined /></template>
          {{ t('refresh') }}
        </a-button>
      </a-space>
      <FieldInput
        v-if="state === 'rotate'"
        :label="t('infrastructureShift')"
        :value="String(selected)"
        :options="[{ value: '-1', label: t('auto') }, ...shifts]"
        :readonly="disabled || loading"
        @change="select"
      />
      <a-alert v-else-if="state" type="info" show-icon :message="t(`infrastructure-${state}`)" />
    </div>
  </div>
</template>
