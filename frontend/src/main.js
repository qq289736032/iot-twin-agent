/**
 * IoT Digital Twin AI — 前端主入口
 *
 * 模块：
 * - scene.js    Three.js 3D 场景管理
 * - ws.js       WebSocket 客户端（断线重连）
 * - ui.js       UI 交互（聊天、设备信息面板、统计）
 */

import { SceneManager } from './scene.js'
import { WsClient } from './ws.js'
import { UIManager } from './ui.js'

console.log('[Main] IoT Digital Twin AI 前端启动')

// ── 初始化各模块 ────────────────────────────────────────────────────

const scene = new SceneManager(document.getElementById('canvas'))
const ws = new WsClient('/ws/twins')
const ui = new UIManager(scene)

// ── WebSocket 事件处理 ──────────────────────────────────────────────

ws.on('snapshot', (data) => {
  console.log(`[WS] 收到全量快照 | 设备数=${data.twins.length}`)
  data.twins.forEach(twin => scene.upsertDevice(twin))
  ui.updateStats(data.twins)
})

ws.on('state_changed', (data) => {
  console.debug(`[WS] 状态变化 | device=${data.device_id}`)
  scene.updateDeviceState(data.device_id, data)
  ui.onDeviceUpdate(data.device_id)
})

ws.on('online_changed', (data) => {
  const status = data.online ? '上线' : '离线'
  console.log(`[WS] 设备${status} | device=${data.device_id}`)
  scene.updateOnlineStatus(data.device_id, data.online)
  ui.onOnlineChange(data.device_id, data.online)
})

ws.on('firmware_upgraded', (data) => {
  console.log(`[WS] 固件升级 | device=${data.device_id} ${data.from_version} → ${data.to_version}`)
  ui.addMessage('system', `🔄 设备 ${data.device_id} 固件升级：${data.from_version} → ${data.to_version}`)
})

ws.on('connected', () => {
  console.log('[WS] WebSocket 连接成功')
  ui.setWsStatus(true)
})

ws.on('disconnected', () => {
  console.warn('[WS] WebSocket 断开，尝试重连...')
  ui.setWsStatus(false)
})

// ── 启动 ────────────────────────────────────────────────────────────

scene.start()
ws.connect()

console.log('[Main] 初始化完成')
