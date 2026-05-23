/**
 * WebSocket 客户端
 * - 自动断线重连（指数退避）
 * - 事件驱动（on/emit 模式）
 */

export class WsClient {
  constructor(path) {
    this._path = path
    this._ws = null
    this._listeners = {}
    this._reconnectDelay = 1000
    this._maxDelay = 30000
    this._reconnectTimer = null
    console.log(`[WS] 客户端初始化 | path=${path}`)
  }

  on(event, callback) {
    if (!this._listeners[event]) this._listeners[event] = []
    this._listeners[event].push(callback)
  }

  _emit(event, data) {
    const handlers = this._listeners[event] || []
    handlers.forEach(h => h(data))
  }

  connect() {
    const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
    const url = `${protocol}//${location.host}${this._path}`
    console.log(`[WS] 尝试连接 | url=${url}`)

    this._ws = new WebSocket(url)

    this._ws.onopen = () => {
      console.log('[WS] 连接成功')
      this._reconnectDelay = 1000  // 重置退避延迟
      this._emit('connected', null)
    }

    this._ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        if (data.event === 'ping') {
          // 心跳响应
          this._ws.send(JSON.stringify({ event: 'pong' }))
          return
        }
        console.debug(`[WS] 收到消息 | event=${data.event}`)
        this._emit(data.event, data)
      } catch (e) {
        console.warn('[WS] 消息解析失败', e)
      }
    }

    this._ws.onclose = (event) => {
      console.warn(`[WS] 连接断开 | code=${event.code} reason=${event.reason}`)
      this._emit('disconnected', null)
      this._scheduleReconnect()
    }

    this._ws.onerror = (error) => {
      console.error('[WS] 连接错误', error)
    }
  }

  _scheduleReconnect() {
    if (this._reconnectTimer) return
    console.log(`[WS] ${this._reconnectDelay}ms 后重连...`)
    this._reconnectTimer = setTimeout(() => {
      this._reconnectTimer = null
      this.connect()
    }, this._reconnectDelay)
    // 指数退避，最大 30 秒
    this._reconnectDelay = Math.min(this._reconnectDelay * 2, this._maxDelay)
  }

  disconnect() {
    if (this._reconnectTimer) {
      clearTimeout(this._reconnectTimer)
      this._reconnectTimer = null
    }
    if (this._ws) {
      this._ws.close()
      this._ws = null
    }
    console.log('[WS] 主动断开连接')
  }
}
