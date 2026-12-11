<script setup>
import { ref, watch } from 'vue'
import { useAuth } from './composables/useAuth'
import { showToast } from './composables/useToast'
import AuthView from './components/AuthView.vue'
import MainLayout from './components/MainLayout.vue'
import DeleteAccountDialog from './components/DeleteAccountDialog.vue'
import ToastHost from './components/ToastHost.vue'

const { session, isAuthenticated, logout } = useAuth()
const deleteAccountOpen = ref(false)

async function handleLogout() {
  await logout()
  showToast('已退出登录')
}

watch(isAuthenticated, (value) => {
  if (!value) deleteAccountOpen.value = false
})
</script>

<template>
  <ToastHost />
  <AuthView v-if="!isAuthenticated" />
  <MainLayout
    v-else
    :username="session.username"
    @logout="handleLogout"
    @delete-account="deleteAccountOpen = true"
  />
  <DeleteAccountDialog
    :open="deleteAccountOpen"
    :username="session.username"
    @close="deleteAccountOpen = false"
    @deleted="deleteAccountOpen = false"
  />
</template>
