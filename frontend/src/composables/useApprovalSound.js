let audioContext = null

export function ensureAudioReady() {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext
    if (!AudioCtx) return
    if (!audioContext) audioContext = new AudioCtx()
    if (audioContext.state === 'suspended') audioContext.resume()
  } catch {
    // 浏览器不支持或未授权音频时静默失败
  }
}

export function playApprovalChime() {
  try {
    ensureAudioReady()
    if (!audioContext || audioContext.state === 'closed') return
    const now = audioContext.currentTime
    ;[880, 1174.66].forEach((frequency, index) => {
      const oscillator = audioContext.createOscillator()
      const gain = audioContext.createGain()
      const start = now + index * 0.12
      oscillator.type = 'sine'
      oscillator.frequency.setValueAtTime(frequency, start)
      gain.gain.setValueAtTime(0.0001, start)
      gain.gain.exponentialRampToValueAtTime(0.16, start + 0.025)
      gain.gain.exponentialRampToValueAtTime(0.0001, start + 0.18)
      oscillator.connect(gain)
      gain.connect(audioContext.destination)
      oscillator.start(start)
      oscillator.stop(start + 0.2)
    })
  } catch {
    // 声音提示失败不影响审批流程
  }
}
