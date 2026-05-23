/**
 * UI 管理器
 * - 聊天消息显示
 * - 设备信息面板
 * - 统计数据更新
 * - 快捷指令按钮
 */

// 型号能力映射（前端展示用）
const MODEL_CAPABILITIES = {
  LB100: ['brightness'],
  LB200: ['brightness', 'color_temp', 'rgb'],
  LB300: ['brightness', 'color_temp', 'rgb', 'scene', 'linkage'],
}

const ROOM_NAMES = {
  living_room: '客厅',
  bedroom: '卧室',
  kitchen: '厨房',
  study: '书房',
  bathroom: '浴室',
}

export class UIManager {
  constructor(scene) {
    this._scene = scene
    this._deviceStats = { total: 0, online: 0, offline: 0 }

    this._chatArea = document.getElementById('chat-area')
    this._input = document.getElementById('user-input')
    this._sendBtn = document.getElementById('send-btn')
    this._deviceInfo = document.getElementById('device-info')

    this._bindEvents(scene)
    console.log('[UI] UIManager 初始化完成')
  }

  _bindEvents(scene) {
    // 发送按钮
    this._sendBtn.addEventListener('click', () => this._sendMessage())

    // 回车发送（Shift+Enter 换行）
    this._input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault()
        this._sendMessage()
      }
    })

    // 快捷指令
    document.querySelectorAll('.quick-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const cmd = btn.dataset.cmd
        this._input.value = cmd
        this._sendMessage()
      })
    })

    // 关闭设备信息面板
    document.getElementById('close-info').addEventListener('click', () => {
      this._deviceInfo.style.display = 'none'
    })

    // 3D 场景设备点击
    scene.onDeviceClick((twin) => this._showDeviceInfo(twin))
  }

  // ── 聊天 ──────────────────────────────────────────────────────────

  async _sendMessage() {
    const text = this._input.value.trim()
    if (!text) return

    this._input.value = ''
    this._sendBtn.disabled = true
    this.addMessage('user', text)

    console.log(`[UI] 发送指令 | message=${text}`)

    try {
      const res = await fetch('/api/agent/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text }),
      })

      if (!res.ok) {
        const err = await res.json()
        throw new Error(err.detail || `HTTP ${res.status}`)
      }

      const data = await res.json()
      console.log(`[UI] Agent 回复 | tool_calls=${data.tool_calls} actions=${data.actions?.length}`)
      this.addMessage('assistant', data.reply)

    } catch (e) {
      console.error('[UI] 请求失败', e)
      this.addMessage('system', `❌ 请求失败：${e.message}`)
    } finally {
      this._sendBtn.disabled = false
      this._input.focus()
    }
  }

  addMessage(role, text) {
    const div = document.createElement('div')
    div.className = `msg ${role}`
    div.textContent = text
    this._chatArea.appendChild(div)
    this._chatArea.scrollTop = this._chatArea.scrollHeight
    console.debug(`[UI] 消息添加 | role=${role} text=${text.slice(0, 50)}`)
  }

  // ── 设备信息面板 ──────────────────────────────────────────────────

  _showDeviceInfo(twin) {
    console.log(`[UI] 显示设备信息 | device=${twin.device_id}`)

    document.getElementById('info-device-id').textContent = twin.device_id
    document.getElementById('info-model').textContent = twin.model_id
    document.getElementById('info-hw').textContent = twin.hardware_version
    document.getElementById('info-fw').textContent = twin.firmware_version
    document.getElementById('info-online').textContent = twin.online ? '🟢 在线' : '🔴 离线'
    document.getElementById('info-brightness').textContent = `${twin.state?.brightness ?? '-'}%`
    document.getElementById('info-colortemp').textContent = twin.state?.color_temp ? `${twin.state.color_temp}K` : '不支持'
    document.getElementById('info-room').textContent = ROOM_NAMES[twin.room] || twin.room

    const caps = MODEL_CAPABILITIES[twin.model_id] || []
    const capsEl = document.getElementById('info-capabilities')
    capsEl.innerHTML = caps.map(c => `<span class="capability-tag">${c}</span>`).join('')

    this._deviceInfo.style.display = 'block'
  }

  // ── 统计更新 ──────────────────────────────────────────────────────

  updateStats(twins) {
    const online = twins.filter(t => t.online).length
    const offline = twins.length - online
    this._deviceStats = { total: twins.length, online, offline }
    this._renderStats()
    console.log(`[UI] 统计更新 | 总=${twins.length} 在线=${online} 离线=${offline}`)
  }

  onDeviceUpdate(device_id) {
    // 如果设备信息面板正在显示该设备，刷新
    const currentId = document.getElementById('info-device-id').textContent
    if (currentId === device_id && this._deviceInfo.style.display !== 'none') {
      const twin = this._scene.getTwin(device_id)
      if (twin) this._showDeviceInfo(twin)
    }
  }

  onOnlineChange(device_id, online) {
    // 更新统计
    const twins = this._scene.getAllTwins()
    this.updateStats(twins)
    this.onDeviceUpdate(device_id)
  }

  _renderStats() {
    document.getElementById('stat-total').textContent = this._deviceStats.total
    document.getElementById('stat-online').textContent = this._deviceStats.online
    document.getElementById('stat-offline').textContent = this._deviceStats.offline
  }

  // ── WebSocket 状态 ────────────────────────────────────────────────

  setWsStatus(connected) {
    const dot = document.getElementById('ws-dot')
    const label = document.getElementById('ws-label')
    if (connected) {
      dot.className = 'ws-dot connected'
      label.textContent = '已连接'
    } else {
      dot.className = 'ws-dot disconnected'
      label.textContent = '重连中...'
    }
  }
}
