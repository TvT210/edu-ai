# 语音服务部署（GPU 机器）：CosyVoice + 适配器

适用：给 edu-ai 接**真实声音克隆**（克隆音色 + 外教朗读）。
业务后端只认我们自己的语音协议（契约 §7），所以这里起两样东西：
**CosyVoice 自带的 FastAPI 服务** + **我们的适配器**（把我们的协议翻译成它的接口）。

> 适配器的映射逻辑已经用桩服务验证过（`backend/tests/local/test_voice_adapter.py`，不需要 GPU），
> 剩下的就是在这台 GPU 机器上把真实模型跑起来。

## 0. 为什么要适配器

| 我们这一侧（业务后端调用） | CosyVoice 那一侧（`runtime/python/fastapi/server.py`） |
| --- | --- |
| `POST /v1/tts` `{text, voice_id, speed}` | `POST /inference_zero_shot`（`tts_text` + `prompt_text` + `prompt_wav`）或 `/inference_cross_lingual` |
| `POST /v1/voices/clone` `{sample_ref, name, voice_id, prompt_text}` | 没有这个接口 → 适配器登记样本 |
| `POST /v1/asr` `{audio_ref}` | CosyVoice 不做识别 → 适配器转 ASR 上游或明确降级 |

要点：CosyVoice 返回的是**裸 int16 PCM**（没有 WAV 头），适配器会按采样率包成 WAV；
克隆 = 登记样本，合成时把样本当 `prompt_wav` 传过去（有转写文本走 zero_shot，没有走 cross_lingual）。

## 1. 起 CosyVoice

任选其一（命令来自 CosyVoice README；模型目录以你要用的模型卡为准）：

```bash
# A) Docker（推荐，依赖都封好了）
docker build -t cosyvoice:v1.0 .
docker run -d --runtime=nvidia -p 50000:50000 cosyvoice:v1.0 /bin/bash -c \
  "cd /opt/CosyVoice/CosyVoice/runtime/python/fastapi && python3 server.py --port 50000 --model_dir iic/CosyVoice-300M && sleep infinity"

# B) conda
conda create -n cosyvoice -y python=3.10
conda activate cosyvoice
# 按 README 装依赖后：
cd runtime/python/fastapi && python3 server.py --port 50000 --model_dir <你的模型目录>
```

自检（能返回音频就说明服务活着）：

```bash
cd runtime/python/fastapi
python3 client.py --port 50000 --mode zero_shot --tts_text "你好" --prompt_wav ../../../asset/zero_shot_prompt.wav
```

## 2. 起适配器

```bash
# 在 edu-ai 仓库根目录（用后端虚拟环境，依赖只有 fastapi/httpx/uvicorn）
export COSYVOICE_BASE_URL=http://127.0.0.1:50000
export COSYVOICE_SAMPLE_RATE=22050     # 300M→22050；CosyVoice2/3.0→24000（按模型卡核对）
export VOICE_STORE_DIR=./data/voice_adapter
export DEFAULT_PROMPT_WAV=             # 可选：内置音色没有样本时的兜底参考音频
export ASR_BASE_URL=                   # 可选：ASR 上游（未配置则识别如实降级）

backend/.venv/bin/python tools/voice_adapter_cosyvoice.py --port 8040
curl http://127.0.0.1:8040/health
```

## 3. 让 edu-ai 后端指向适配器

`config.yaml`（本地文件，不入库）：

```yaml
tutor:
  voice_provider: http
  voice_base_url: http://127.0.0.1:8040/v1
  tts_reference: false        # 这是真引擎，不是参考服务
  clone_provider: http
  clone_base_url: http://127.0.0.1:8040/v1
  clone_reference: false
  asr_provider: null          # 没接 ASR 就留空（学生会被提示改用文字输入）
```

> 注意：后端和适配器**必须能互相访问**。如果后端在本机、GPU 在另一台机器，
> `voice_base_url` 要填 GPU 机器的 IP，并且适配器用 `--host 0.0.0.0` 启动。

## 4. 端到端自检

```bash
# 1) 克隆（consent 必须是 true；样本至少 3 秒）
curl -X POST http://127.0.0.1:8000/api/v1/tutor/voices/clone \
  -H "X-Student-Id: stu-01" \
  -F "sample=@my_voice.wav" -F "name=我的音色" -F "consent=true" \
  -F "prompt_text=I am recording my voice for the cloning test."

# 2) 看音色表里有没有它（cloned=true）
curl -H "X-Student-Id: stu-01" http://127.0.0.1:8000/api/v1/tutor/voices

# 3) 用它建会话并发一轮（audio_ref 应指向真实 WAV）
curl -X POST http://127.0.0.1:8000/api/v1/tutor/sessions \
  -H "Content-Type: application/json" -H "X-Student-Id: stu-01" \
  -d '{"level":"basic","voice_id":"v-clone-xxxx"}'
```

## 5. 常见问题

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| 播放出来是噪音/无声 | 采样率不对（PCM 被按错采样率包成 WAV） | 调 `COSYVOICE_SAMPLE_RATE`（看模型卡） |
| 503「没有参考音频」 | 用的内置音色，CosyVoice 需要参考音频 | 先克隆音色，或配 `DEFAULT_PROMPT_WAV` |
| 克隆相似度一般 | 没给样本转写文本（走了 cross_lingual） | 克隆时传 `prompt_text`（参考音频的转写） |
| ASR 一直是"请改用文字输入" | 没配 `ASR_BASE_URL` | 接一个 ASR 服务（FunASR/SenseVoice 等），或先接受降级 |
| 适配器连不上上游 | CosyVoice 服务没起 / 端口不通 | 先用它的 `client.py` 自检，再看适配器 `/health` 的 `upstream` |

## 6. 换别的引擎

再写一个适配器即可（业务后端不动）：实现 `/v1/tts`、`/v1/voices/clone`、`/v1/asr` 三个接口，
把请求翻译成目标引擎的调用。可选目标见缺陷登记 O-11 的调研结论
（VoxCPM2 走 vLLM-Omni 的 OpenAI 兼容 API、GPT-SoVITS 自带 `api_v2.py`、MOSS-TTS-Nano 纯 CPU）。
