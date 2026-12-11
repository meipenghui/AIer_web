<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import ApprovalCard from './ApprovalCard.vue'
import ChatMessage from './ChatMessage.vue'
import TodoPanel from './TodoPanel.vue'
import { apiStream } from '../services/http'
import { showToast } from '../composables/useToast'
import { ensureAudioReady, playApprovalChime } from '../composables/useApprovalSound'
import { readSseStream } from '../utils/sse'

const props = defineProps({
  active: { type: Boolean, default: false },
  threadId: { type: Number, required: true },
})

const emit = defineEmits(['lock-thread'])

const messages = ref([])
const todos = ref([])
const inputText = ref('')
const chatStatus = ref('')
const isChatting = ref(false)
const abortController = ref(null)
const pendingApprovalId = ref(null)
const messageList = ref(null)

let sequence = 0
let requestVersion = 0

const pendingApproval = computed(
  () => messages.value.find((message) => message.id === pendingApprovalId.value) || null,
)

const canSend = computed(() => !isChatting.value && !pendingApproval.value)

function scheduleScroll() {
  nextTick(() => {
    requestAnimationFrame(() => {
      const element = messageList.value
      if (element) element.scrollTop = element.scrollHeight
    })
  })
}

function createUserMessage(text) {
  const message = { id: ++sequence, role: 'user', text }
  messages.value.push(message)
  const reactiveMessage = messages.value[messages.value.length - 1]
  scheduleScroll()
  return reactiveMessage
}

function createAiMessage() {
  const message = {
    id: ++sequence,
    role: 'ai',
    text: '',
    reasoning: '',
    meta: '',
    error: '',
    empty: false,
    done: false,
    hasApproval: false,
  }
  messages.value.push(message)
  const reactiveMessage = messages.value[messages.value.length - 1]
  scheduleScroll()
  return reactiveMessage
}

function createApprovalMessage(event, sourceMessageId) {
  const message = {
    id: ++sequence,
    role: 'approval',
    sourceMessageId,
    actions: Array.isArray(event.action_requests) ? event.action_requests : [],
    reviews: Array.isArray(event.review_configs) ? event.review_configs : [],
    status: 'pending',
    result: '',
    error: '',
    hasRejected: false,
    collapsed: false,
  }
  if (!message.actions.length) return null

  messages.value.push(message)
  const reactiveMessage = messages.value[messages.value.length - 1]
  pendingApprovalId.value = message.id
  playApprovalChime()
  showToast('⚠️ 有工具执行需要你的批准')
  scheduleScroll()
  return reactiveMessage
}

function handleStreamEvent(event, aiMessage) {
  if (event.error) {
    chatStatus.value = ''
    aiMessage.error = `Agent 异常：${event.error}`
    showToast(aiMessage.error, 'err')
    scheduleScroll()
    return
  }

  if (event.type === 'approval_request') {
    aiMessage.hasApproval = true
    createApprovalMessage(event, aiMessage.id)
    scheduleScroll()
    return
  }

  if (event.status !== undefined) {
    chatStatus.value = event.status || ''
    return
  }

  if (event.type === 'reasoning') {
    aiMessage.reasoning += event.text || ''
  } else if (event.type === 'todos') {
    todos.value = Array.isArray(event.todos) ? event.todos : []
  } else if (event.type === 'task_summary') {
    aiMessage.meta = `⏱ 用时 ${event.duration_seconds}s ｜ 🔢 消耗 ${event.total_tokens} tokens`
  } else if (event.text !== undefined) {
    aiMessage.text += event.text || ''
  }

  scheduleScroll()
}

async function consumeStream(response, aiMessage) {
  await readSseStream(response, (event) => handleStreamEvent(event, aiMessage))
  aiMessage.done = true
  if (!aiMessage.text && !aiMessage.reasoning && !aiMessage.hasApproval && !aiMessage.error) {
    aiMessage.empty = true
  }
  scheduleScroll()
}

function beginBusy() {
  requestVersion += 1
  const controller = new AbortController()
  abortController.value = controller
  isChatting.value = true
  return { version: requestVersion, signal: controller.signal }
}

function finishBusy(version) {
  if (version !== requestVersion) return
  isChatting.value = false
  abortController.value = null
  chatStatus.value = ''
  scheduleScroll()
}

function handleStreamError(error, aiMessage) {
  if (error.name === 'AbortError') {
    aiMessage.done = true
    aiMessage.meta = '⛔ 已手动停止'
    return
  }
  showToast(error.message, 'err')
  aiMessage.done = true
  aiMessage.error = `请求出错：${error.message}`
}

async function sendMessage() {
  if (isChatting.value) return
  if (pendingApproval.value) {
    showToast('请先处理待审批的工具执行', 'err')
    return
  }

  const text = inputText.value.trim()
  if (!text) return

  inputText.value = ''
  ensureAudioReady()
  const { version, signal } = beginBusy()
  createUserMessage(text)
  const aiMessage = createAiMessage()

  try {
    const response = await apiStream('/api/chat', {
      method: 'POST',
      body: { message: text, thread_id: props.threadId },
      signal,
    })
    await consumeStream(response, aiMessage)
  } catch (error) {
    handleStreamError(error, aiMessage)
  } finally {
    finishBusy(version)
  }
}

async function submitApproval(approvalMessage, decisions) {
  if (isChatting.value) return

  const sourceMessage = messages.value.find(
    (message) => message.id === approvalMessage.sourceMessageId,
  )

  approvalMessage.status = 'submitting'
  approvalMessage.error = ''
  approvalMessage.collapsed = true
  scheduleScroll()
  pendingApprovalId.value = null
  ensureAudioReady()
  const { version, signal } = beginBusy()

  try {
    const response = await apiStream('/api/chat/resume', {
      method: 'POST',
      body: { thread_id: props.threadId, decisions },
      signal,
    })

    const approvedCount = decisions.filter((decision) => decision.type === 'approve').length
    const rejectedCount = decisions.length - approvedCount
    approvalMessage.status = 'done'
    approvalMessage.hasRejected = rejectedCount > 0
    approvalMessage.result = rejectedCount
      ? `✅ 已批准 ${approvedCount} 项 ｜ ⛔ 已拒绝 ${rejectedCount} 项`
      : `✅ 已批准 ${approvedCount} 项`

    if (sourceMessage) await consumeStream(response, sourceMessage)
  } catch (error) {
    approvalMessage.status = 'pending'
    approvalMessage.collapsed = false
    scheduleScroll()
    if (error.name === 'AbortError') {
      approvalMessage.error = '已停止审批请求。'
    } else {
      approvalMessage.error = error.message
      showToast(error.message, 'err')
    }
    if (!pendingApprovalId.value) pendingApprovalId.value = approvalMessage.id
  } finally {
    finishBusy(version)
  }
}

function stopChat() {
  abortController.value?.abort()
}

function onEnter(event) {
  if (event.isComposing || event.shiftKey) return
  event.preventDefault()
  sendMessage()
}

function resetConversation() {
  requestVersion += 1
  abortController.value?.abort()
  abortController.value = null
  isChatting.value = false
  pendingApprovalId.value = null
  chatStatus.value = ''
  messages.value = []
  todos.value = []
  inputText.value = ''
}

watch(() => props.threadId, resetConversation)
watch(
  [isChatting, pendingApprovalId],
  ([busy, approvalId]) => emit('lock-thread', Boolean(busy || approvalId)),
  { immediate: true },
)

onBeforeUnmount(() => {
  requestVersion += 1
  abortController.value?.abort()
})
</script>

<template>
  <div class="page" :class="{ active }">
    <div class="page-head">
      <h3>💬 智能对话</h3>
      <div id="chat-status">{{ chatStatus }}</div>
      <div class="extra">会话 #{{ threadId }}</div>
    </div>

    <div id="chat-messages" ref="messageList">
      <template v-for="message in messages" :key="message.id">
        <ChatMessage v-if="message.role !== 'approval'" :message="message" />
        <ApprovalCard
          v-else
          :approval="message"
          :disabled="isChatting"
          :collapsed="message.collapsed"
          @toggle="message.collapsed = !message.collapsed"
          @submit="(decisions) => submitApproval(message, decisions)"
        />
      </template>
    </div>

    <TodoPanel :todos="todos" />

    <div class="input-area">
      <textarea
        v-model="inputText"
        placeholder="输入你的任务，Enter 发送，Shift+Enter 换行…"
        @keydown.enter="onEnter"
      ></textarea>
      <button v-if="!isChatting" :disabled="!canSend" @click="sendMessage">发送</button>
      <button v-else class="btn-ghost" @click="stopChat">停止</button>
    </div>
  </div>
</template>
