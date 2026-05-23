/**
 * Three.js 3D 场景管理器
 *
 * 场景结构：
 * - 3个虚拟房间（客厅/卧室/厨房）
 * - 每台设备渲染为发光球体 + PointLight
 * - 状态变化实时映射到颜色/亮度/发光效果
 */

import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'

// 型号颜色标识（用于区分不同型号）
const MODEL_BASE_COLORS = {
  LB100: 0xffffff,   // 白色（入门款）
  LB200: 0x60a5fa,   // 蓝色（中端款）
  LB300: 0xa78bfa,   // 紫色（旗舰款）
}

// 房间布局定义
const ROOM_LAYOUT = {
  living_room: { x: -8, z: -4, w: 10, d: 8, label: '客厅', color: 0x1a2332 },
  bedroom:     { x:  4, z: -4, w: 8,  d: 8, label: '卧室', color: 0x1a2820 },
  kitchen:     { x: -8, z:  6, w: 8,  d: 6, label: '厨房', color: 0x2a1a1a },
  study:       { x:  2, z:  6, w: 6,  d: 6, label: '书房', color: 0x1a1a2a },
  bathroom:    { x: 10, z:  6, w: 5,  d: 5, label: '浴室', color: 0x1a2a2a },
}

// 色温到 RGB 颜色的映射（简化版）
function colorTempToHex(kelvin) {
  if (!kelvin) return 0xffffff
  const t = (kelvin - 2700) / (6500 - 2700)  // 0=暖黄, 1=冷白
  const r = Math.round(255)
  const g = Math.round(200 + t * 55)
  const b = Math.round(100 + t * 155)
  return (r << 16) | (g << 8) | b
}

export class SceneManager {
  constructor(canvas) {
    this._canvas = canvas
    this._devices = new Map()       // device_id → { mesh, light, twin }
    this._raycaster = new THREE.Raycaster()
    this._mouse = new THREE.Vector2()
    this._onDeviceClick = null      // 点击回调
    this._roomDeviceCount = {}      // 房间设备计数，用于布局

    this._initScene()
    this._initRooms()
    this._initLights()
    this._bindEvents()

    console.log('[Scene] 3D 场景初始化完成')
  }

  // ── 场景初始化 ────────────────────────────────────────────────────

  _initScene() {
    const w = this._canvas.clientWidth || window.innerWidth * 0.7
    const h = this._canvas.clientHeight || window.innerHeight

    this._renderer = new THREE.WebGLRenderer({
      canvas: this._canvas,
      antialias: true,
      alpha: false,
    })
    this._renderer.setSize(w, h)
    this._renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    this._renderer.shadowMap.enabled = true
    this._renderer.shadowMap.type = THREE.PCFSoftShadowMap
    this._renderer.toneMapping = THREE.ACESFilmicToneMapping
    this._renderer.toneMappingExposure = 0.8

    this._scene = new THREE.Scene()
    this._scene.background = new THREE.Color(0x0a0e1a)
    this._scene.fog = new THREE.Fog(0x0a0e1a, 30, 80)

    this._camera = new THREE.PerspectiveCamera(60, w / h, 0.1, 200)
    this._camera.position.set(0, 18, 22)
    this._camera.lookAt(0, 0, 0)

    this._controls = new OrbitControls(this._camera, this._renderer.domElement)
    this._controls.enableDamping = true
    this._controls.dampingFactor = 0.05
    this._controls.maxPolarAngle = Math.PI / 2.2
    this._controls.minDistance = 5
    this._controls.maxDistance = 50
  }

  _initRooms() {
    const floorMat = new THREE.MeshLambertMaterial({ color: 0x1a1f2e, side: THREE.DoubleSide })
    const wallMat = new THREE.MeshLambertMaterial({ color: 0x0f1520, transparent: true, opacity: 0.6 })

    for (const [roomId, layout] of Object.entries(ROOM_LAYOUT)) {
      // 地板
      const floor = new THREE.Mesh(
        new THREE.PlaneGeometry(layout.w, layout.d),
        new THREE.MeshLambertMaterial({ color: layout.color })
      )
      floor.rotation.x = -Math.PI / 2
      floor.position.set(layout.x + layout.w / 2, 0, layout.z + layout.d / 2)
      floor.receiveShadow = true
      this._scene.add(floor)

      // 房间边框线
      const edges = new THREE.EdgesGeometry(new THREE.BoxGeometry(layout.w, 0.02, layout.d))
      const line = new THREE.LineSegments(edges, new THREE.LineBasicMaterial({ color: 0x1e3a5f, opacity: 0.5, transparent: true }))
      line.position.set(layout.x + layout.w / 2, 0.01, layout.z + layout.d / 2)
      this._scene.add(line)

      // 房间标签（用简单的 sprite 模拟）
      this._addRoomLabel(layout.label, layout.x + layout.w / 2, layout.z + layout.d / 2)

      this._roomDeviceCount[roomId] = 0
    }

    // 全局地板
    const globalFloor = new THREE.Mesh(
      new THREE.PlaneGeometry(60, 60),
      new THREE.MeshLambertMaterial({ color: 0x070b14 })
    )
    globalFloor.rotation.x = -Math.PI / 2
    globalFloor.position.y = -0.01
    globalFloor.receiveShadow = true
    this._scene.add(globalFloor)
  }

  _addRoomLabel(text, x, z) {
    // 用 canvas 绘制文字贴图
    const canvas = document.createElement('canvas')
    canvas.width = 256
    canvas.height = 64
    const ctx = canvas.getContext('2d')
    ctx.fillStyle = 'rgba(0,0,0,0)'
    ctx.fillRect(0, 0, 256, 64)
    ctx.fillStyle = '#4b6cb7'
    ctx.font = 'bold 28px sans-serif'
    ctx.textAlign = 'center'
    ctx.fillText(text, 128, 40)

    const texture = new THREE.CanvasTexture(canvas)
    const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: texture, transparent: true, opacity: 0.7 }))
    sprite.position.set(x, 0.1, z)
    sprite.scale.set(4, 1, 1)
    this._scene.add(sprite)
  }

  _initLights() {
    // 环境光
    const ambient = new THREE.AmbientLight(0x1a2040, 2)
    this._scene.add(ambient)

    // 方向光（模拟月光）
    const dirLight = new THREE.DirectionalLight(0x3050a0, 0.5)
    dirLight.position.set(10, 20, 10)
    this._scene.add(dirLight)
  }

  _bindEvents() {
    window.addEventListener('resize', () => this._onResize())
    this._canvas.addEventListener('click', (e) => this._onCanvasClick(e))
  }

  _onResize() {
    const container = this._canvas.parentElement
    const w = container.clientWidth
    const h = container.clientHeight
    this._camera.aspect = w / h
    this._camera.updateProjectionMatrix()
    this._renderer.setSize(w, h)
  }

  // ── 设备管理 ──────────────────────────────────────────────────────

  upsertDevice(twin) {
    if (this._devices.has(twin.device_id)) {
      this._updateDeviceMesh(twin.device_id, twin)
      return
    }

    const layout = ROOM_LAYOUT[twin.room] || ROOM_LAYOUT.living_room
    const count = this._roomDeviceCount[twin.room] || 0
    this._roomDeviceCount[twin.room] = count + 1

    // 在房间内均匀分布设备位置
    const cols = Math.ceil(Math.sqrt(20))  // 假设每房间最多20台
    const col = count % cols
    const row = Math.floor(count / cols)
    const x = layout.x + 1 + col * (layout.w - 2) / cols
    const z = layout.z + 1 + row * (layout.d - 2) / Math.ceil(20 / cols)

    // 灯泡几何体（球体）
    const geometry = new THREE.SphereGeometry(0.25, 16, 16)
    const color = twin.online
      ? colorTempToHex(twin.state?.color_temp)
      : 0x333333
    const material = new THREE.MeshStandardMaterial({
      color,
      emissive: twin.online ? color : 0x000000,
      emissiveIntensity: twin.online ? (twin.state?.brightness || 100) / 100 * 1.5 : 0,
      roughness: 0.3,
      metalness: 0.1,
    })

    const mesh = new THREE.Mesh(geometry, material)
    mesh.position.set(x, 1.5, z)
    mesh.castShadow = true
    mesh.userData = { device_id: twin.device_id }
    this._scene.add(mesh)

    // 点光源（模拟灯泡发光）
    const lightColor = twin.online ? colorTempToHex(twin.state?.color_temp) : 0x000000
    const lightIntensity = twin.online ? (twin.state?.brightness || 100) / 100 * 3 : 0
    const pointLight = new THREE.PointLight(lightColor, lightIntensity, 4)
    pointLight.position.copy(mesh.position)
    this._scene.add(pointLight)

    this._devices.set(twin.device_id, { mesh, light: pointLight, twin })
    console.debug(`[Scene] 设备添加 | device=${twin.device_id} model=${twin.model_id} room=${twin.room}`)
  }

  _updateDeviceMesh(device_id, twin) {
    const entry = this._devices.get(device_id)
    if (!entry) return
    entry.twin = twin
    this._applyStateToMesh(entry, twin.online, twin.state)
  }

  updateDeviceState(device_id, data) {
    const entry = this._devices.get(device_id)
    if (!entry) return
    if (data.state) {
      Object.assign(entry.twin.state, data.state)
    }
    if (data.online !== undefined) {
      entry.twin.online = data.online
    }
    this._applyStateToMesh(entry, entry.twin.online, entry.twin.state)
  }

  updateOnlineStatus(device_id, online) {
    const entry = this._devices.get(device_id)
    if (!entry) return
    entry.twin.online = online
    this._applyStateToMesh(entry, online, entry.twin.state)
  }

  _applyStateToMesh(entry, online, state) {
    const { mesh, light } = entry
    if (!online) {
      // 离线：灰色，无发光
      mesh.material.color.setHex(0x2a2a2a)
      mesh.material.emissive.setHex(0x000000)
      mesh.material.emissiveIntensity = 0
      light.intensity = 0
      return
    }

    const brightness = (state?.brightness ?? 100) / 100
    const colorHex = state?.rgb
      ? ((state.rgb.r << 16) | (state.rgb.g << 8) | state.rgb.b)
      : colorTempToHex(state?.color_temp)

    mesh.material.color.setHex(colorHex)
    mesh.material.emissive.setHex(colorHex)
    mesh.material.emissiveIntensity = brightness * 1.5
    light.color.setHex(colorHex)
    light.intensity = brightness * 3
  }

  // ── 点击检测 ──────────────────────────────────────────────────────

  _onCanvasClick(event) {
    const rect = this._canvas.getBoundingClientRect()
    this._mouse.x = ((event.clientX - rect.left) / rect.width) * 2 - 1
    this._mouse.y = -((event.clientY - rect.top) / rect.height) * 2 + 1

    this._raycaster.setFromCamera(this._mouse, this._camera)
    const meshes = [...this._devices.values()].map(d => d.mesh)
    const intersects = this._raycaster.intersectObjects(meshes)

    if (intersects.length > 0) {
      const device_id = intersects[0].object.userData.device_id
      const entry = this._devices.get(device_id)
      if (entry && this._onDeviceClick) {
        this._onDeviceClick(entry.twin)
      }
    }
  }

  onDeviceClick(callback) {
    this._onDeviceClick = callback
  }

  getTwin(device_id) {
    return this._devices.get(device_id)?.twin
  }

  getAllTwins() {
    return [...this._devices.values()].map(d => d.twin)
  }

  // ── 渲染循环 ──────────────────────────────────────────────────────

  start() {
    const animate = () => {
      requestAnimationFrame(animate)
      this._controls.update()
      this._renderer.render(this._scene, this._camera)
    }
    animate()
    console.log('[Scene] 渲染循环启动')
  }
}
