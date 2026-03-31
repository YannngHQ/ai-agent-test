# 常见问题排错指南

## 一、环境和连接问题

### Q1: `ConnectionError: Connection refused`

**原因：** Ollama 服务没有运行

**解决：**
```bash
# macOS: 确保 Ollama 应用已启动
# 或在终端启动
ollama serve

# 验证
curl http://localhost:11434/api/tags
```

### Q2: `Model not found: qwen2.5:7b`

**原因：** 模型还没下载

**解决：**
```bash
ollama pull qwen2.5:7b
# 等待下载完成（约 4.5GB）
```

### Q3: `ModuleNotFoundError: No module named 'langchain_ollama'`

**原因：** 依赖没安装，或者没用 `uv run`

**解决：**
```bash
uv sync              # 安装依赖
uv run python xxx.py # 用 uv run 执行（它会自动使用虚拟环境）
```

---

## 二、模型输出问题

### Q4: 模型回复是英文/乱码/答非所问

**原因：** 提示词不够明确

**解决：**
- System Prompt 中明确要求 "请用中文回答"
- 降低 temperature（比如 0.3）让输出更稳定
- 更换更大的模型试试

### Q5: 结构化输出 (with_structured_output) 经常失败

**原因：** 小模型的指令遵循能力有限

**解决：**
- 在 prompt 中给出明确的 JSON 格式示例
- 添加重试机制（参考 `16_error_handling.py`）
- 考虑用更大的模型（如 qwen2.5:14b）

### Q6: Agent 不调用工具 / 工具调用格式错误

**原因：** 小模型的 function calling 能力不稳定

**解决：**
- 工具的 `description` 要写清楚什么时候用
- 用户问题要明确，给 Agent 足够的线索
- 可以试试更大的模型

---

## 三、RAG / 向量数据库问题

### Q7: `OllamaEmbeddings` 报错或效果差

**原因：** 用聊天模型做 embedding 效果不如专用模型

**解决：**
```bash
# 下载专用的 embedding 模型
ollama pull nomic-embed-text

# 代码中改为
embeddings = OllamaEmbeddings(model="nomic-embed-text")
```

### Q8: RAG 检索到的文档和问题不相关

**原因：** 文档切分策略或 embedding 模型选择不当

**解决：**
- 调整切分大小（chunk_size）：太大→信息混杂，太小→语义不完整
- 增加 k 值（返回更多文档）
- 用更好的 embedding 模型
- 检查文档内容是否确实包含答案

---

## 四、性能问题

### Q9: 模型响应很慢（>30秒）

**可能原因：**
1. 本地 GPU/内存不够 → Ollama 用 CPU 推理（很慢）
2. 上下文太长（消息历史太多）
3. 模型太大

**解决：**
- 检查 Ollama 是否在用 GPU：`ollama ps`
- 减少消息历史长度
- 使用更小的模型（如 qwen2.5:3b）
- 使用流式输出改善体验

### Q10: 内存不足 / OOM

**解决：**
- 用更小的模型：`ollama run qwen2.5:3b`
- 关闭不需要的应用释放内存
- Mac 用户：确保有足够的 Unified Memory

---

## 五、生产部署问题

### Q11: FastAPI 服务启动后前端 CORS 报错

**原因：** 跨域请求被拒绝

**解决：** 确认 `17_api_service.py` 中已配置 CORS：
```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # 改为你的前端域名
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### Q12: 多个请求同时来，响应变慢

**原因：** LLM 推理是计算密集型，一个请求就占满了资源

**解决：**
- 使用请求队列
- 配置并发限制
- 考虑用多个 Ollama 实例做负载均衡
- 简单问题用小模型，复杂问题用大模型

---

## 六、快速排查清单

遇到问题时，按这个顺序检查：

```
1. ✅ Ollama 是否在运行？        → curl http://localhost:11434
2. ✅ 模型是否已下载？           → ollama list
3. ✅ 依赖是否安装？             → uv sync
4. ✅ 是否用 uv run 执行？       → uv run python xxx.py
5. ✅ 错误信息是什么？           → 看完整的 Traceback
6. ✅ 是代码问题还是模型问题？   → 降低 temperature 试试
7. ✅ 是否是模型能力不足？       → 换更大的模型试试
```
