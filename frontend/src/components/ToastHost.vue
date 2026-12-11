<script setup>
import { toastState } from '../composables/useToast'
</script>

<template>
  <div class="toast" :class="[{ show: toastState.visible }, toastState.type]">
    {{ toastState.message }}
  </div>
</template>
