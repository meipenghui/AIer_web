function parseBlock(block) {
  const dataLines = block
    .split(/\r?\n/)
    .filter((line) => line.startsWith('data:'))
    .map((line) => line.slice(5).replace(/^ /, ''))

  if (!dataLines.length) return null
  const payload = dataLines.join('\n').trim()
  if (!payload || payload === '[DONE]') return null

  try {
    return JSON.parse(payload)
  } catch {
    return null
  }
}

export async function readSseStream(response, onEvent) {
  if (!response.body) throw new Error('当前浏览器不支持流式响应')

  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''

  const flushEvents = () => {
    while (true) {
      const separator = buffer.match(/\r?\n\r?\n/)
      if (!separator) break
      const block = buffer.slice(0, separator.index)
      buffer = buffer.slice(separator.index + separator[0].length)
      const event = parseBlock(block)
      if (event) onEvent(event)
    }
  }

  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      flushEvents()
    }
    buffer += decoder.decode()
    if (buffer.trim()) {
      const event = parseBlock(buffer)
      if (event) onEvent(event)
    }
  } finally {
    reader.releaseLock()
  }
}
