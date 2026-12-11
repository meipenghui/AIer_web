<script setup>
import { computed, ref, watch } from 'vue'
import { apiRequest } from '../services/http'
import { showToast } from '../composables/useToast'
import { clampPercent, formatNumber } from '../utils/format'

const props = defineProps({
  active: { type: Boolean, default: false },
  threadId: { type: Number, default: 1 },
})

const queryThreadId = ref(props.threadId)
const result = ref(null)
const loading = ref(false)
const error = ref('')

const percentage = computed(() => clampPercent(result.value?.usage_percentage ?? 0))

watch(
  () => props.active,
  (active) => {
    if (active) queryThreadId.value = props.threadId
  },
)

watch(
  () => props.threadId,
  (threadId) => {
    if (props.active) queryThreadId.value = threadId
  },
)

async function queryStatus() {
  const threadId = Number.parseInt(queryThreadId.value, 10)
  if (!Number.isInteger(threadId) || threadId <= 0) {
    showToast('请输入有效的会话 ID', 'err')
    return
  }

  loading.value = true
  error.value = ''
  try {
    result.value = await apiRequest(`/api/agent/status?thread_id=${threadId}`)
  } catch (requestError) {
    result.value = null
    error.value = `查询失败：${requestError.message}`
    showToast(requestError.message, 'err')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="page" :class="{ active }">
    <div class="page-head">
      <h3>📊 Agent 运行状态</h3>
      <div class="extra">查看指定会话的上下文与工具调用统计</div>
    </div>

    <div class="page-body">
      <form class="query-row" @submit.prevent="queryStatus">
        <input v-model="queryThreadId" type="number" placeholder="会话 ID" min="1" />
        <button type="submit" :disabled="loading">{{ loading ? '查询中…' : '🔍 查询' }}</button>
      </form>

      <div v-if="result">
        <div class="stat-grid">
          <div class="stat-card">
            <div class="k">历史消息总数</div>
            <div class="v">{{ result.message_count }}</div>
          </div>
          <div class="stat-card">
            <div class="k">用户消息</div>
            <div class="v">{{ result.human_message_count }}</div>
          </div>
          <div class="stat-card">
            <div class="k">AI 回复</div>
            <div class="v">{{ result.ai_message_count }}</div>
          </div>
          <div class="stat-card">
            <div class="k">工具消息</div>
            <div class="v">{{ result.tool_message_count ?? 0 }}</div>
          </div>
          <div class="stat-card">
            <div class="k">工具调用次数</div>
            <div class="v">{{ result.tool_call_count }}</div>
          </div>
          <div class="stat-card">
            <div class="k">估算 Token 占用</div>
            <div class="v">{{ formatNumber(result.estimated_tokens) }}</div>
          </div>
          <div class="stat-card">
            <div class="k">上下文上限</div>
            <div class="v">{{ formatNumber(result.context_window_limit) }}</div>
          </div>
        </div>

        <div class="usage-wrap">
          <div class="sec-title">
            上下文窗口占用率：<span style="color: var(--primary)">{{ percentage }}%</span>
          </div>
          <div class="usage-bar"><i :style="{ width: `${percentage}%` }"></i></div>
        </div>
      </div>

      <div v-else class="hint status-error" style="margin-top: 16px">
        {{ error || '输入会话 ID 并查询。若该会话还没有任何记录，将返回 404。' }}
      </div>
    </div>
  </div>
</template>
