"""将自建 HTTP AI 网关封装为 LangChain ChatModel，可直接用于 Agent/Chain/RAG。"""

import json
from typing import Any, Iterator

import requests
from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult


class ChatGateway(BaseChatModel):
    """自建 HTTP AI 网关的 LangChain ChatModel 封装（URL 与鉴权头按网关实现调整）。"""

    gateway_url: str = "https://your-ai-gateway.example.com/api/v2/llm/chat"
    api_key: str = ""
    model_name: str = "qwen-max"
    provider: str = "ali"
    gateway_uid: str = ""
    gateway_product_name: str = ""
    temperature: float = 0.6
    max_tokens: int = 4000

    @property
    def _llm_type(self) -> str:
        return "http-chat-gateway"

    def _build_headers(self) -> dict:
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
            "AI-Gateway-Uid": self.gateway_uid,
            "AI-Gateway-Product-Name": self.gateway_product_name,
            "AI-Gateway-Intention-Code": "",
            "X-Action-Id": "",
        }

    def _messages_to_dicts(self, messages: list[BaseMessage]) -> list[dict]:
        role_map = {"human": "user", "ai": "assistant", "system": "system"}
        return [
            {"role": role_map.get(m.type, m.type), "content": m.content}
            for m in messages
        ]

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        payload = {
            "model": self.model_name,
            "messages": self._messages_to_dicts(messages),
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "stream": False,
            "provider": self.provider,
        }
        resp = requests.post(
            self.gateway_url,
            headers=self._build_headers(),
            json=payload,
            timeout=60,
        )
        resp.raise_for_status()
        data = resp.json()
        text = data["choices"][0]["text"]
        return ChatResult(
            generations=[ChatGeneration(message=AIMessage(content=text))]
        )

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        payload = {
            "model": self.model_name,
            "messages": self._messages_to_dicts(messages),
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "stream": True,
            "provider": self.provider,
        }
        with requests.post(
            self.gateway_url,
            headers=self._build_headers(),
            json=payload,
            stream=True,
            timeout=60,
        ) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines(decode_unicode=True):
                if not line or not line.startswith("data:"):
                    continue
                data_str = line.split("data:", 1)[1].strip()
                if data_str == "[DONE]":
                    break
                chunk = json.loads(data_str)
                choice = chunk["choices"][0]
                content = choice.get("text", "") or choice.get("delta", {}).get(
                    "content", ""
                )
                if content:
                    msg_chunk = ChatGenerationChunk(
                        message=AIMessageChunk(content=content)
                    )
                    if run_manager:
                        run_manager.on_llm_new_token(content)
                    yield msg_chunk
