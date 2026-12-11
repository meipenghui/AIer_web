<script setup>
import { ref } from 'vue'

defineProps({
  todos: { type: Array, default: () => [] },
})

const open = ref(true)
</script>

<template>
  <div v-if="todos.length" id="todo-panel" style="display: block">
    <div class="t-head" @click="open = !open">📋 任务清单（点击展开/收起）</div>
    <div v-show="open" class="t-list">
      <div v-for="(todo, index) in todos" :key="index" class="t-item">
        <span class="t-badge" :class="todo.status || 'pending'">{{ todo.status || 'pending' }}</span>
        <span>{{ todo.content || todo.title || '' }}</span>
      </div>
    </div>
  </div>
</template>
