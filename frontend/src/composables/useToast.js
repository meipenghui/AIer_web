import { reactive } from 'vue'

export const toastState = reactive({
  message: '',
  type: '',
  visible: false,
})

let timer = null

export function showToast(message, type = '') {
  toastState.message = message
  toastState.type = type
  toastState.visible = true
  clearTimeout(timer)
  timer = setTimeout(() => {
    toastState.visible = false
  }, 2600)
}

export function useToast() {
  return { toastState, showToast }
}
