<script setup>
import { computed, ref } from 'vue'
import { formatApprovalArgs } from '../utils/format'

const props = defineProps({
  approval: { type: Object, required: true },
  disabled: { type: Boolean, default: false },
  collapsed: { type: Boolean, default: false },
})

const emit = defineEmits(['submit', 'toggle'])
const selected = ref(props.approval.actions.map(() => null))

function allowed(index, choice) {
  const review = props.approval.reviews?.[index] || {}
  const decisions = Array.isArray(review.allowed_decisions) && review.allowed_decisions.length
    ? review.allowed_decisions
    : ['approve', 'reject']
  return decisions.includes(choice)
}

const ready = computed(
  () => selected.value.length === props.approval.actions.length
    && selected.value.every((choice) => choice === 'approve' || choice === 'reject'),
)

const locked = computed(
  () => props.disabled
    || props.approval.status === 'submitting'
    || props.approval.status === 'done',
)

const headTitle = computed(() => {
  if (props.approval.status === 'submitting') return '审批已提交，正在继续执行'
  if (props.approval.status === 'done') return '本回合审批已完成'
  if (props.approval.status === 'error') return '审批提交失败'
  return '工具执行需要你的批准'
})

const statusText = computed(() => {
  if (props.approval.status === 'submitting') return '执行中'
  if (props.approval.status === 'done') return '已处理'
  if (props.approval.status === 'error') return '失败'
  return '待审批'
})

const collapsedSummary = computed(() => {
  if (props.approval.status === 'done') {
    return props.approval.result || `${props.approval.actions.length} 个操作已完成审批`
  }
  if (props.approval.status === 'submitting') return '审批已提交，Agent 正在继续执行…'
  if (props.approval.status === 'error') return props.approval.error || '提交失败，点击展开重试'
  return `${props.approval.actions.length} 个操作待审批 · 点击展开查看详情`
})

const hint = computed(() => {
  if (props.approval.status === 'submitting') return '正在提交审批…'
  if (props.approval.status === 'done') return '审批已提交，Agent 正在继续执行…'
  if (props.disabled) return 'Agent 正在执行，请稍候…'
  if (props.approval.status === 'error') return '提交失败，可重新选择后重试。'
  return ready.value ? '确认后将立即继续执行。' : '每一项都需要选择“批准”或“拒绝”。'
})

function choose(index, choice) {
  if (locked.value) return
  selected.value[index] = choice
}

function submit() {
  if (!ready.value || locked.value) return
  emit('submit', selected.value.map((type) => ({ type })))
}
</script>

<template>
  <div class="msg approval" :class="[`status-${approval.status}`, { collapsed }]">
    <div class="approval-head" @click="emit('toggle')">
      <span class="approval-shield">🛡️</span>
      <span class="approval-title">{{ headTitle }}</span>
      <span class="approval-badge">{{ statusText }}</span>
      <span class="approval-chevron">{{ collapsed ? '展开 ▾' : '收起 ▴' }}</span>
    </div>

    <div v-if="collapsed" class="approval-collapsed-summary">{{ collapsedSummary }}</div>

    <template v-else>
      <div class="approval-sub">请检查下面的命令或参数。批准后 Agent 才会继续执行。</div>

      <div v-for="(action, index) in approval.actions" :key="index" class="approval-item">
        <div class="approval-tool">{{ action.name || 'unknown_tool' }}</div>
        <div v-if="action.description" class="approval-desc">{{ action.description }}</div>
        <pre class="approval-args">{{ formatApprovalArgs(action.args) }}</pre>

        <div class="approval-choices">
          <button
            v-if="allowed(index, 'approve')"
            :class="{ 'selected-approve': selected[index] === 'approve' }"
            :disabled="locked"
            @click="choose(index, 'approve')"
          >
            ✅ 批准
          </button>
          <button
            v-if="allowed(index, 'reject')"
            class="btn-danger"
            :class="{ 'selected-reject': selected[index] === 'reject' }"
            :disabled="locked"
            @click="choose(index, 'reject')"
          >
            ⛔ 拒绝
          </button>
        </div>
      </div>

      <div class="approval-footer">
        <div class="hint">{{ hint }}</div>
        <button :disabled="!ready || locked" @click="submit">
          {{ approval.status === 'submitting' ? '提交中…' : '提交审批' }}
        </button>
      </div>

      <div
        v-if="approval.result"
        class="approval-result"
        :class="approval.hasRejected ? 'no' : 'ok'"
      >
        {{ approval.result }}
      </div>
      <div v-if="approval.error" class="approval-error">{{ approval.error }}</div>
    </template>
  </div>
</template>
