<script setup>
import MarkdownView from './MarkdownView.vue'

defineProps({
  message: { type: Object, required: true },
})
</script>

<template>
  <div v-if="message.role === 'user'" class="msg user">{{ message.text }}</div>
  <div v-else class="msg ai">
    <details v-if="message.reasoning" class="reasoning">
      <summary>💭 思考过程（思维链）</summary>
      <div class="r-body">{{ message.reasoning }}</div>
    </details>

    <div class="answer">
      <MarkdownView v-if="message.text" :text="message.text" />
      <span v-else-if="message.error" class="error-reply">{{ message.error }}</span>
      <span v-else-if="message.done || message.empty" class="empty-reply">
        （无文本回复，任务可能已通过工具调用完成）
      </span>
    </div>

    <div v-if="message.error && message.text" class="approval-error">{{ message.error }}</div>
    <div v-if="message.meta" class="meta show">{{ message.meta }}</div>
  </div>
</template>
