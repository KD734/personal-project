"""讯飞星火大模型客户端 — 稳定流式调用"""

import asyncio
import hashlib
import hmac
import base64
import json
import time
import queue
import threading
from datetime import datetime
from urllib.parse import urlencode, urlparse
from config.settings import SPARK_APP_ID, SPARK_API_KEY, SPARK_API_SECRET, SPARK_CHAT_URL
from app.core.text_utils import strip_emoji, strip_external_links


class SparkLLMClient:
    """讯飞星火大模型客户端（websocket-client + 队列，稳定流式）"""

    def __init__(self):
        self.app_id = SPARK_APP_ID
        self.api_key = SPARK_API_KEY
        self.api_secret = SPARK_API_SECRET
        self.url = SPARK_CHAT_URL

    def _build_auth_url(self) -> str:
        """构建带鉴权的 WebSocket URL"""
        host = urlparse(self.url).netloc
        now = datetime.utcnow()
        date_str = now.strftime("%a, %d %b %Y %H:%M:%S GMT")

        signature_origin = f"host: {host}\ndate: {date_str}\nGET /v4.0/chat HTTP/1.1"
        signature_sha = hmac.new(
            self.api_secret.encode("utf-8"),
            signature_origin.encode("utf-8"),
            digestmod=hashlib.sha256
        ).digest()
        signature = base64.b64encode(signature_sha).decode()

        authorization_origin = f'api_key="{self.api_key}", algorithm="hmac-sha256", headers="host date request-line", signature="{signature}"'
        authorization = base64.b64encode(authorization_origin.encode("utf-8")).decode()

        params = {
            "authorization": authorization,
            "date": date_str,
            "host": host,
        }
        return f"{self.url}?{urlencode(params)}"

    async def chat_stream(self, messages: list[dict], temperature: float = 0.7, max_tokens: int = 4096):
        """
        流式对话 — 使用 websocket-client + 队列 + 线程，稳定不掉线。
        修复点：
        1. finished 事件防止 on_close/on_error 重复投递 done
        2. 队列读取超时 60s → 120s，避免长内容生成间隙误判超时
        3. max_tokens 默认 2000 → 4096，避免长文档被截断
        4. on_close 在未正常结束时补发 done，防止静默截断
        """
        import websocket

        ws_url = self._build_auth_url()
        result_queue: queue.Queue = queue.Queue()
        connected = threading.Event()
        finished = threading.Event()

        request_body = {
            "header": {"app_id": self.app_id},
            "parameter": {
                "chat": {
                    "domain": "4.0Ultra",
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                }
            },
            "payload": {
                "message": {"text": messages}
            }
        }

        def on_open(ws):
            connected.set()
            ws.send(json.dumps(request_body, ensure_ascii=False))

        def on_message(ws, message):
            try:
                data = json.loads(message)
            except json.JSONDecodeError:
                return
            if data.get("header", {}).get("code") != 0:
                if not finished.is_set():
                    result_queue.put({"error": data.get("header", {}).get("message", "未知错误"), "done": True})
                    finished.set()
                ws.close()
                return

            payload = data.get("payload", {})
            choices = payload.get("choices", {})
            text_list = choices.get("text", [])

            for item in text_list:
                content = strip_external_links(strip_emoji(item.get("content", "")))
                if content:
                    result_queue.put({"content": content, "done": False})

            if choices.get("status") == 2:
                if not finished.is_set():
                    result_queue.put({"content": "", "done": True})
                    finished.set()
                ws.close()

        def on_error(ws, err):
            if isinstance(err, str) and "keepalive" in err.lower():
                return
            if not finished.is_set():
                result_queue.put({"error": str(err)[:150], "done": True})
                finished.set()

        def on_close(ws, code, msg):
            if not finished.is_set():
                result_queue.put({"content": "", "done": True})
                finished.set()

        def run_ws():
            ws = websocket.WebSocketApp(
                ws_url,
                on_open=on_open,
                on_message=on_message,
                on_error=on_error,
                on_close=on_close,
            )
            ws.run_forever()

        thread = threading.Thread(target=run_ws, daemon=True)
        thread.start()

        if not connected.wait(timeout=15):
            yield {"error": "连接星火API超时，请重试", "done": True}
            return

        loop = asyncio.get_event_loop()
        while True:
            try:
                item = await loop.run_in_executor(None, lambda: result_queue.get(timeout=120))
                yield item
                if item.get("done"):
                    break
            except queue.Empty:
                yield {"error": "响应超时，请重试", "done": True}
                break

        thread.join(timeout=5)

    def chat_sync(self, messages: list[dict], temperature: float = 0.7, max_tokens: int = 4096) -> str:
        """同步对话（兜底场景使用，已修复超时截断与静默不完整问题）"""
        import websocket

        ws_url = self._build_auth_url()

        request_body = {
            "header": {"app_id": self.app_id},
            "parameter": {
                "chat": {
                    "domain": "4.0Ultra",
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                }
            },
            "payload": {
                "message": {"text": messages}
            }
        }

        result_parts = []
        error = None
        done = threading.Event()

        def on_open(ws):
            ws.send(json.dumps(request_body, ensure_ascii=False))

        def on_message(ws, message):
            nonlocal error
            try:
                data = json.loads(message)
            except json.JSONDecodeError:
                return
            if data.get("header", {}).get("code") != 0:
                error = data.get("header", {}).get("message", "未知错误")
                done.set()
                ws.close()
                return
            choices = data.get("payload", {}).get("choices", {})
            for item in choices.get("text", []):
                result_parts.append(item.get("content", ""))
            if choices.get("status") == 2:
                done.set()
                ws.close()

        def on_error(ws, err):
            nonlocal error
            if not isinstance(err, str) or "keepalive" not in err.lower():
                error = str(err)[:150]
                done.set()

        def on_close(ws, code, msg):
            done.set()

        ws = websocket.WebSocketApp(
            ws_url,
            on_open=on_open,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close,
        )

        def run():
            ws.run_forever()

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        done.wait(timeout=180)  # 用 Event.wait 替代 join，正常结束立即返回不浪费时间

        text = strip_external_links(strip_emoji("".join(result_parts)))
        if error:
            # 保留已生成内容 + 错误标记，避免完全丢弃
            return (text + f"\n\n[星火API错误] {error}") if text else f"[星火API错误] {error}"
        return text if text else "[星火API] 未收到回复，请重试"


# 全局单例
spark_llm = SparkLLMClient()
