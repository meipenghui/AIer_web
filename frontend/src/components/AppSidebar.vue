<script setup>
const props = defineProps({
  username: { type: String, default: '' },
  threadId: { type: Number, default: 1 },
  activePage: { type: String, default: 'chat' },
  threadLocked: { type: Boolean, default: false },
})

const emit = defineEmits(['update:threadId', 'select', 'logout', 'delete-account'])

const navItems = [
  { key: 'chat', icon: '💬', label: '智能对话' },
  { key: 'config', icon: '⚙️', label: '模型配置' },
  { key: 'status', icon: '📊', label: 'Agent 状态' },
]

function onThreadChange(event) {
  const value = Number.parseInt(event.target.value, 10)
  emit('update:threadId', Number.isInteger(value) && value > 0 ? value : 1)
}
</script>

<template>
  <aside class="sidebar">
    <h2>⚡ AIer</h2>

    <div
      v-for="item in navItems"
      :key="item.key"
      class="nav-item"
      :class="{ active: activePage === item.key }"
      @click="emit('select', item.key)"
    >
      {{ item.icon }} {{ item.label }}
    </div>

    <div class="spacer"></div>

    <div class="thread-box">
      <label>当前会话 ID（thread_id）</label>
      <input
        :value="threadId"
        type="number"
        min="1"
        :disabled="threadLocked"
        @change="onThreadChange"
      />
      <div class="hint">
        {{ threadLocked ? 'Agent 执行或等待审批期间不可切换会话。' : '不同会话 ID 对应相互隔离的对话上下文。' }}
      </div>
    </div>

    <div class="user-box">
      <div class="name">👤 <span>{{ username }}</span></div>
      <div class="user-actions">
        <button class="btn-ghost user-logout" @click="emit('logout')">退出登录</button>
        <button
          class="account-delete-trigger"
          :disabled="threadLocked"
          :title="threadLocked ? 'Agent 执行或等待审批期间不可注销账号' : '永久注销当前账号'"
          @click="emit('delete-account')"
        >
          注销账号
        </button>
      </div>
    </div>
  </aside>
</template>

<style scoped>
.user-actions {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.user-logout {
  width: 100%;
}

.account-delete-trigger {
  width: 100%;
  padding: 8px 10px;
  border: 1px solid transparent;
  border-radius: 9px;
  background: transparent;
  color: #c45e6c;
  box-shadow: none;
  font-size: 12.5px;
  font-weight: 600;
}

.account-delete-trigger:hover {
  border-color: #f0cbd2;
  background: #fff2f4;
  color: #b54757;
  box-shadow: none;
  transform: none;
}

.account-delete-trigger:disabled {
  border-color: transparent;
  background: transparent;
  color: #b5c5d0;
}
</style>
