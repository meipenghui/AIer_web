<script setup>
import { ref, watch } from 'vue'
import AppSidebar from './AppSidebar.vue'
import ChatPage from './ChatPage.vue'
import ConfigPage from './ConfigPage.vue'
import StatusPage from './StatusPage.vue'

defineProps({
  username: { type: String, default: '' },
})

const emit = defineEmits(['logout', 'delete-account'])
const activePage = ref('chat')
const threadLocked = ref(false)

function readThreadId() {
  try {
    const value = Number.parseInt(localStorage.getItem('aier_thread_id') || '1', 10)
    return Number.isInteger(value) && value > 0 ? value : 1
  } catch {
    return 1
  }
}

const threadId = ref(readThreadId())

watch(threadId, (value) => {
  try {
    localStorage.setItem('aier_thread_id', String(value))
  } catch {
    // 忽略存储失败
  }
})
</script>

<template>
  <div id="main-view">
    <AppSidebar
      :username="username"
      :thread-id="threadId"
      :active-page="activePage"
      :thread-locked="threadLocked"
      @update:thread-id="threadId = $event"
      @select="activePage = $event"
      @logout="emit('logout')"
      @delete-account="emit('delete-account')"
    />

    <div class="content">
      <ChatPage
        :active="activePage === 'chat'"
        :thread-id="threadId"
        @lock-thread="threadLocked = $event"
      />
      <ConfigPage :active="activePage === 'config'" />
      <StatusPage :active="activePage === 'status'" :thread-id="threadId" />
    </div>
  </div>
</template>
