"""
IoT AI Agent

职责：
- 接收自然语言指令
- 通过 LLM Function Calling 解析意图
- 调度对应的设备操作函数
- 感知设备能力约束，给出明确说明
- 返回结构化执行结果
"""

from __future__ import annotations

import json
from typing import Any

from openai import AsyncOpenAI

from ..config import settings
from ..logger import get_logger
from ..models.registry import MODEL_REGISTRY, FIRMWARE_COMPATIBILITY
from ..services.capability_checker import capability_checker
from ..services.twin_store import twin_store
from .tools import TOOLS

logger = get_logger("agent")

SYSTEM_PROMPT = """你是一个智能照明设备管理助手，负责管理一批智能灯泡设备的数字孪生系统。

你可以：
1. 查询设备状态（在线数量、固件分布、房间分布等）
2. 控制设备（调节亮度、色温、RGB颜色）
3. 分析固件发版风险（哪些设备兼容、哪些不兼容）

设备型号说明：
- LB100：入门款，仅支持亮度调节，运行 1.x 固件
- LB200：中端款，支持亮度+色温+RGB，运行 2.x 固件  
- LB300：旗舰款，支持全部功能，运行 3.x 固件

房间名称：living_room（客厅）、bedroom（卧室）、kitchen（厨房）、study（书房）、bathroom（浴室）

重要规则：
- 执行控制操作前，系统会自动检查设备能力，不支持的操作会跳过并告知原因
- 回复使用中文，简洁清晰
- 如果操作影响多台设备，汇报成功/跳过/失败的数量和原因
"""


class IoTAgent:
    """IoT 设备 AI Agent"""

    def __init__(self) -> None:
        self._client = self._build_client()
        logger.info(
            f"IoTAgent 初始化 | provider={settings.llm_provider} "
            f"model={self._get_model_name()}"
        )

    def _build_client(self) -> AsyncOpenAI:
        if settings.llm_provider == "ollama":
            return AsyncOpenAI(
                base_url=f"{settings.ollama_base_url}/v1",
                api_key="ollama",
            )
        # 优先级：DEEPSEEK_API_KEY > OPENAI_API_KEY
        api_key = settings.deepseek_api_key or settings.openai_api_key
        # 优先级：DEEPSEEK_BASE_URL > OPENAI_BASE_URL > 默认 DeepSeek
        base_url = settings.deepseek_base_url or settings.openai_base_url
        if not base_url and settings.deepseek_api_key:
            base_url = "https://api.deepseek.com"

        if not api_key:
            logger.error("未配置 API Key！请设置环境变量 DEEPSEEK_API_KEY 或 OPENAI_API_KEY")

        kwargs = {"api_key": api_key}
        if base_url:
            kwargs["base_url"] = base_url

        logger.info(f"LLM 客户端配置 | base_url={base_url or 'OpenAI官方'} model={self._get_model_name()}")
        return AsyncOpenAI(**kwargs)

    def _get_model_name(self) -> str:
        if settings.llm_provider == "ollama":
            return settings.ollama_model
        return settings.openai_model

    # ── 主入口 ──────────────────────────────────────────────────────

    async def chat(self, user_message: str) -> dict[str, Any]:
        """
        处理用户自然语言指令，返回执行结果。

        Returns:
            {
                "reply": str,           # AI 回复文本
                "actions": list[dict],  # 执行的操作列表
                "tool_calls": int,      # 调用工具次数
            }
        """
        logger.info(f"收到用户指令 | message={user_message[:100]}")

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ]

        actions = []
        tool_call_count = 0

        # Function Calling 循环（支持多轮工具调用）
        while True:
            logger.debug(f"调用 LLM | model={self._get_model_name()} messages={len(messages)}")
            response = await self._client.chat.completions.create(
                model=self._get_model_name(),
                messages=messages,
                tools=TOOLS,
                tool_choice="auto",
                temperature=0.1,
            )

            message = response.choices[0].message

            if not message.tool_calls:
                # LLM 直接回复，无需调用工具
                reply = message.content or "操作完成"
                logger.info(f"AI 直接回复 | reply={reply[:100]}")
                break

            # 处理工具调用
            messages.append(message)
            for tool_call in message.tool_calls:
                tool_call_count += 1
                func_name = tool_call.function.name
                func_args = json.loads(tool_call.function.arguments)

                logger.info(f"工具调用 | func={func_name} args={func_args}")

                result = await self._dispatch(func_name, func_args)
                actions.append({"function": func_name, "args": func_args, "result": result})

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(result, ensure_ascii=False, default=str),
                })

                logger.debug(f"工具返回 | func={func_name} result_keys={list(result.keys()) if isinstance(result, dict) else type(result)}")

        logger.info(
            f"指令处理完成 | tool_calls={tool_call_count} actions={len(actions)}"
        )
        return {
            "reply": reply,
            "actions": actions,
            "tool_calls": tool_call_count,
        }

    # ── 工具调度器 ──────────────────────────────────────────────────

    async def _dispatch(self, func_name: str, args: dict) -> dict:
        """将 LLM 的 function_call 路由到对应的处理函数"""
        handlers = {
            "query_devices": self._query_devices,
            "set_device_state": self._set_device_state,
            "get_firmware_impact": self._get_firmware_impact,
            "get_firmware_distribution": self._get_firmware_distribution,
            "get_model_info": self._get_model_info,
        }
        handler = handlers.get(func_name)
        if not handler:
            logger.warning(f"未知工具函数 | func={func_name}")
            return {"error": f"未知函数 {func_name}"}
        try:
            return await handler(**args)
        except Exception as e:
            logger.error(f"工具执行异常 | func={func_name} error={e}", exc_info=True)
            return {"error": str(e)}

    # ── 工具实现 ────────────────────────────────────────────────────

    async def _query_devices(
        self,
        model: str | None = None,
        online: bool | None = None,
        room: str | None = None,
        firmware: str | None = None,
    ) -> dict:
        twins = twin_store.query(
            model_id=model, online=online, room=room, firmware_version=firmware
        )
        logger.info(f"查询设备 | 条件=model:{model} online:{online} room:{room} | 结果={len(twins)}台")
        return {
            "total": len(twins),
            "devices": [
                {
                    "device_id": t.device_id,
                    "model": t.model_id,
                    "firmware": t.firmware_version,
                    "online": t.online,
                    "room": t.room,
                    "brightness": t.state.brightness,
                    "color_temp": t.state.color_temp,
                }
                for t in twins[:20]  # 最多返回 20 台，避免 token 过多
            ],
            "note": f"共 {len(twins)} 台，仅展示前 20 台" if len(twins) > 20 else "",
        }

    async def _set_device_state(
        self,
        device_id: str | None = None,
        room: str | None = None,
        brightness: int | None = None,
        color_temp: int | None = None,
        rgb: dict | None = None,
    ) -> dict:
        """能力感知的设备状态设置，自动跳过不支持的设备"""

        # 确定目标设备列表
        if device_id:
            twin = twin_store.get(device_id)
            targets = [twin] if twin else []
        elif room:
            targets = twin_store.query(room=room, online=True)
        else:
            return {"error": "必须指定 device_id 或 room"}

        if not targets:
            return {"error": "未找到目标设备", "device_id": device_id, "room": room}

        # 构建操作列表
        operations: dict[str, Any] = {}
        if brightness is not None:
            operations["set_brightness"] = {"brightness": brightness}
        if color_temp is not None:
            operations["set_color_temp"] = {"color_temp": color_temp}
        if rgb is not None:
            operations["set_rgb"] = {"rgb": rgb}

        if not operations:
            return {"error": "未指定任何操作参数"}

        success_list = []
        skipped_list = []
        offline_list = []

        for twin in targets:
            if not twin.online:
                offline_list.append({"device_id": twin.device_id, "reason": "设备离线"})
                continue

            patch = {}
            skip_reasons = []

            for op_name, op_params in operations.items():
                ok, reason = capability_checker.check(twin, op_name)
                if ok:
                    patch.update(op_params)
                else:
                    skip_reasons.append(reason)

            if patch:
                await twin_store.update_state(twin.device_id, patch)
                success_list.append({
                    "device_id": twin.device_id,
                    "model": twin.model_id,
                    "applied": patch,
                    "skipped_ops": skip_reasons,
                })
            else:
                skipped_list.append({
                    "device_id": twin.device_id,
                    "model": twin.model_id,
                    "reasons": skip_reasons,
                })

        logger.info(
            f"批量设置状态 | 目标={len(targets)}台 "
            f"成功={len(success_list)} 跳过={len(skipped_list)} 离线={len(offline_list)}"
        )

        return {
            "summary": {
                "total": len(targets),
                "success": len(success_list),
                "skipped_capability": len(skipped_list),
                "offline": len(offline_list),
            },
            "success_devices": success_list[:10],
            "skipped_devices": skipped_list[:10],
            "offline_devices": offline_list[:5],
        }

    async def _get_firmware_impact(self, firmware_version: str) -> dict:
        from ..models.registry import FIRMWARE_COMPATIBILITY
        matched = None
        for prefix, compat in FIRMWARE_COMPATIBILITY.items():
            if firmware_version.startswith(prefix):
                matched = compat
                break

        if not matched:
            return {"error": f"未找到固件 {firmware_version} 的兼容性规则"}

        all_twins = twin_store.get_all()
        compatible = [t for t in all_twins if matched.is_compatible_with(t.model_id, t.hardware_version)]
        incompatible = [t for t in all_twins if not matched.is_compatible_with(t.model_id, t.hardware_version)]

        logger.info(
            f"固件影响分析 | version={firmware_version} "
            f"兼容={len(compatible)}台 不兼容={len(incompatible)}台"
        )

        return {
            "firmware_version": firmware_version,
            "compatible_count": len(compatible),
            "incompatible_count": len(incompatible),
            "compatible_models": matched.compatible_models,
            "incompatible_models": list({t.model_id for t in incompatible}),
            "recommendation": matched.release_notes,
        }

    async def _get_firmware_distribution(self) -> dict:
        dist = twin_store.firmware_distribution()
        total = twin_store.count()
        logger.info(f"固件分布查询 | 总设备={total}")
        return {"total_devices": total, "distribution": dist}

    async def _get_model_info(self, model_id: str) -> dict:
        model_def = MODEL_REGISTRY.get(model_id)
        if not model_def:
            return {"error": f"未知型号 {model_id}"}
        return {
            "model_id": model_def.model_id,
            "name": model_def.name,
            "description": model_def.description,
            "capabilities": [c.value for c in model_def.capabilities],
            "supported_firmware": model_def.supported_firmware_prefix,
            "hardware_versions": model_def.hardware_versions,
            "lifecycle_status": model_def.lifecycle_status,
        }


# 全局单例
iot_agent = IoTAgent()
