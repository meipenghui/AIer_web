<script setup>
import { reactive, ref } from 'vue'
import { apiRequest } from '../services/http'
import { showToast } from '../composables/useToast'

defineProps({
  active: { type: Boolean, default: false },
})

const providers = [
  { value: 'deepseek', label: 'deepseek' },
  { value: 'openai', label: 'openai' },
  { value: 'anthropic', label: 'anthropic' },
  { value: 'qwen', label: 'qwen（通义千问）' },
  { value: 'zhipuai', label: 'zhipuai（智谱）' },
  { value: 'moonshot', label: 'moonshot（Kimi）' },
  { value: 'volcengine', label: 'volcengine（豆包）' },
  { value: 'tencent', label: 'tencent（混元）' },
  { value: 'google_genai', label: 'google_genai' },
  { value: 'ollama', label: 'ollama（本地）' },
]

const form = reactive({
  provider: 'deepseek',
  model: '',
  apiKeys: '',
  baseUrl: '',
  temperature: 0.7,
  maxTokens: '',
  timeout: 60,
  maxRetries: 2,
})

const saving = ref(false)

async function saveConfig() {
  if (saving.value) return

  const model = form.model.trim()
  const keys = form.apiKeys.split('\n').map((key) => key.trim()).filter(Boolean)
  const temperature = Number(form.temperature)
  const timeout = form.timeout === '' ? 60 : Number(form.timeout)
  const maxRetries = Number(form.maxRetries)
  const maxTokens = form.maxTokens === '' ? null : Number(form.maxTokens)

  if (!model) return showToast('请填写模型名称', 'err')
  if (!keys.length) return showToast('请至少填写一个 API Key', 'err')
  if (!Number.isFinite(temperature) || temperature < 0 || temperature > 2) {
    return showToast('Temperature 需在 0~2 之间', 'err')
  }
  if (!Number.isFinite(timeout) || timeout <= 0) {
    return showToast('超时时间必须大于 0', 'err')
  }
  if (!Number.isInteger(maxRetries) || maxRetries < 0) {
    return showToast('重试次数不能为负', 'err')
  }
  if (maxTokens !== null && (!Number.isInteger(maxTokens) || maxTokens <= 0)) {
    return showToast('Max Tokens 必须是正整数或留空', 'err')
  }

  saving.value = true
  try {
    const data = await apiRequest('/api/agent_config', {
      method: 'POST',
      body: {
        provider: form.provider,
        model,
        api_key_list: keys,
        base_url: form.baseUrl.trim() || null,
        temperature,
        max_tokens: maxTokens,
        timeout,
        max_retries: maxRetries,
      },
    })
    showToast(data.msg || '配置已保存', 'ok')
  } catch (error) {
    showToast(error.message, 'err')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="page" :class="{ active }">
    <div class="page-head">
      <h3>⚙️ 模型配置</h3>
      <div class="extra">配置属于你自己的私有模型，保存后立即生效</div>
    </div>

    <div class="page-body">
      <form class="card" @submit.prevent="saveConfig">
        <div class="grid2">
          <div>
            <label>Provider（模型提供商）*</label>
            <select v-model="form.provider">
              <option v-for="provider in providers" :key="provider.value" :value="provider.value">
                {{ provider.label }}
              </option>
            </select>
          </div>
          <div>
            <label>模型名称 *</label>
            <input v-model="form.model" placeholder="如 deepseek-chat / gpt-4o" />
          </div>
        </div>

        <label>API Key 列表 *（每行一个，将加密存储）</label>
        <textarea
          v-model="form.apiKeys"
          rows="3"
          placeholder="sk-xxxxxxxx&#10;sk-yyyyyyyy"
        ></textarea>

        <label>Base URL（可选，中转站 / 本地 Ollama 地址）</label>
        <input
          v-model="form.baseUrl"
          placeholder="如 https://api.deepseek.com 或 http://localhost:11434/v1"
        />

        <div class="grid2">
          <div>
            <label>Temperature（0 ~ 2）</label>
            <input v-model.number="form.temperature" type="number" min="0" max="2" step="0.1" />
          </div>
          <div>
            <label>Max Tokens（可选）</label>
            <input v-model="form.maxTokens" type="number" placeholder="留空则不限制" min="1" />
          </div>
          <div>
            <label>超时时间（秒）</label>
            <input v-model.number="form.timeout" type="number" min="1" step="1" />
          </div>
          <div>
            <label>失败重试次数</label>
            <input v-model.number="form.maxRetries" type="number" min="0" step="1" />
          </div>
        </div>

        <button type="submit" style="width: 100%; margin-top: 24px" :disabled="saving">
          {{ saving ? '保存中…' : '💾 保存配置' }}
        </button>
        <div class="hint" style="margin-top: 12px">
          ⚠️ 保存后旧配置立即被替换；不配置时对话将使用系统默认模型。
        </div>
      </form>
    </div>
  </div>
</template>
