<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useAuth } from '../composables/useAuth'
import { showToast } from '../composables/useToast'

const props = defineProps({
  open: { type: Boolean, default: false },
  username: { type: String, default: '' },
})

const emit = defineEmits(['close', 'deleted'])
const { deleteAccount } = useAuth()
const confirmation = ref('')
const loading = ref(false)
const error = ref('')
const confirmationInput = ref(null)

const matchesUsername = computed(
  () => Boolean(props.username) && confirmation.value.trim() === props.username.trim(),
)

watch(
  () => props.open,
  async (open) => {
    if (!open) return
    confirmation.value = ''
    error.value = ''
    await nextTick()
    confirmationInput.value?.focus()
  },
)

function close() {
  if (!loading.value) emit('close')
}

async function confirmDelete() {
  if (!matchesUsername.value || loading.value) return

  loading.value = true
  error.value = ''
  try {
    await deleteAccount()
    showToast('账号已注销', 'ok')
    emit('deleted')
  } catch (deleteError) {
    error.value = deleteError?.message || '注销失败，请稍后重试'
    showToast(error.value, 'err')
  } finally {
    loading.value = false
  }
}

function onGlobalKeydown(event) {
  if (props.open && event.key === 'Escape') close()
}

onMounted(() => window.addEventListener('keydown', onGlobalKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onGlobalKeydown))
</script>

<template>
  <Teleport to="body">
    <Transition name="account-dialog">
      <div v-if="open" class="account-dialog-mask" @click.self="close">
        <section
          class="account-dialog"
          role="dialog"
          aria-modal="true"
          aria-labelledby="account-dialog-title"
        >
          <div class="account-dialog-head">
            <div class="account-dialog-icon">!</div>
            <div>
              <h3 id="account-dialog-title">注销账号</h3>
              <p>注销后无法恢复，请确认你已经备份需要保留的内容。</p>
            </div>
          </div>

          <div class="account-dialog-warning">
            <strong>注销后系统会立即删除：</strong>
            <ul>
              <li>当前用户账号与登录权限</li>
              <li>已保存的模型配置与 API Key</li>
              <li>全部会话记录与 Agent 长期记忆</li>
              <li>当前用户的 Agent 缓存实例</li>
            </ul>
          </div>

          <label class="account-confirm-label" for="account-confirm-input">
            请输入用户名 <b>{{ username }}</b> 以确认
          </label>
          <input
            id="account-confirm-input"
            ref="confirmationInput"
            v-model="confirmation"
            class="account-confirm-input"
            :disabled="loading"
            autocomplete="off"
            placeholder="输入完整用户名"
            @keydown.enter.stop.prevent="confirmDelete"
          />

          <p v-if="error" class="account-dialog-error">{{ error }}</p>
          <p v-else class="account-dialog-hint">
            {{ matchesUsername ? '用户名已确认，可以永久注销账号。' : '用户名完全一致后才能继续。' }}
          </p>

          <div class="account-dialog-actions">
            <button type="button" class="btn-ghost" :disabled="loading" @click="close">
              取消
            </button>
            <button
              type="button"
              class="account-confirm-button"
              :disabled="!matchesUsername || loading"
              @click="confirmDelete"
            >
              {{ loading ? '注销中…' : '永久注销账号' }}
            </button>
          </div>
        </section>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.account-dialog-mask {
  position: fixed;
  inset: 0;
  z-index: 1000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: rgba(30, 62, 81, .34);
  backdrop-filter: blur(7px);
}

.account-dialog {
  width: min(470px, 100%);
  max-height: calc(100vh - 40px);
  overflow-y: auto;
  padding: 25px;
  border: 1px solid #d6eaf7;
  border-radius: 22px;
  background: linear-gradient(145deg, #ffffff, #f7fcff);
  box-shadow: 0 26px 70px rgba(24, 84, 116, .24);
}

.account-dialog-head {
  display: flex;
  align-items: flex-start;
  gap: 13px;
}

.account-dialog-icon {
  width: 40px;
  height: 40px;
  display: grid;
  place-items: center;
  flex-shrink: 0;
  border: 1px solid #f1c8cf;
  border-radius: 13px;
  background: linear-gradient(135deg, #fff4f5, #ffe9ed);
  color: #c85161;
  font-size: 22px;
  font-weight: 800;
}

.account-dialog h3 {
  margin: 1px 0 5px;
  color: #173f55;
  font-size: 20px;
}

.account-dialog-head p {
  color: #6d8a9c;
  font-size: 12.5px;
  line-height: 1.6;
}

.account-dialog-warning {
  margin-top: 18px;
  padding: 13px 15px;
  border: 1px solid #f1d0d5;
  border-radius: 13px;
  background: linear-gradient(135deg, #fff9fa, #fff1f3);
  color: #79545c;
  font-size: 12.5px;
}

.account-dialog-warning strong {
  color: #aa4c5b;
}

.account-dialog-warning ul {
  margin: 7px 0 0 19px;
  line-height: 1.75;
}

.account-confirm-label {
  display: block;
  margin-top: 18px;
  color: #4d7086;
  font-size: 13px;
  font-weight: 600;
}

.account-confirm-label b {
  color: #0e84ae;
}

.account-dialog .account-confirm-input {
  height: 45px;
  margin-top: 7px;
  border-radius: 11px;
  background: #fff;
}

.account-dialog-hint,
.account-dialog-error {
  min-height: 18px;
  margin-top: 7px;
  font-size: 12px;
}

.account-dialog-hint {
  color: #7894a6;
}

.account-dialog-error {
  color: #c85161;
}

.account-dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 9px;
  margin-top: 16px;
}

.account-dialog-actions button {
  min-width: 112px;
  height: 42px;
  padding: 0 16px;
  border-radius: 11px;
  font-size: 13.5px;
}

.account-dialog .account-confirm-button {
  border: none;
  background: linear-gradient(135deg, #ef7181, #d44e60);
  color: #fff;
  box-shadow: 0 8px 18px rgba(202, 71, 87, .20);
}

.account-dialog .account-confirm-button:hover {
  background: linear-gradient(135deg, #f28291, #df5c6d);
  box-shadow: 0 10px 22px rgba(202, 71, 87, .27);
}

.account-dialog .account-confirm-button:disabled {
  background: #f0dfe2;
  color: #bb9ca2;
  box-shadow: none;
  transform: none;
}

.account-dialog-enter-active,
.account-dialog-leave-active {
  transition: opacity .2s ease;
}

.account-dialog-enter-active .account-dialog,
.account-dialog-leave-active .account-dialog {
  transition: transform .2s ease, opacity .2s ease;
}

.account-dialog-enter-from,
.account-dialog-leave-to {
  opacity: 0;
}

.account-dialog-enter-from .account-dialog,
.account-dialog-leave-to .account-dialog {
  opacity: 0;
  transform: translateY(8px) scale(.98);
}
</style>
