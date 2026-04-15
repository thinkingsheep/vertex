# Vertex AI Gemini 调用完整记录

## 项目信息

- **使用项目：** `gen-lang-client-0049394641`（Google AI Studio 自动创建的项目）
- **认证方式：** Vertex AI Express Mode API Key（文本/图像）+ ADC（视频）
- **Free Trial 赠金：** $379，到期日 2026-06-19

---

## 可用功能一览

| 功能 | 模型 | 认证 | 端点方法 |
|------|------|------|----------|
| 文本生成 | `gemini-3.1-flash-lite-preview` | Express Mode Key | `streamGenerateContent` |
| 文本生成（强） | `gemini-3.1-pro-preview` | Express Mode Key | `streamGenerateContent` |
| 图像生成 | `imagen-3.0-generate-001` | Express Mode Key | `predict` |
| 图像生成（Gemini） | `gemini-3.1-flash-image-preview` | Express Mode Key | `generateContent` |
| 视频生成 | `veo-3.1-generate-001` | ADC | google-genai SDK |

---

## 认证方式

### Express Mode API Key（文本 + 图像）

无需 OAuth2 / ADC，直接用 API Key。

获取位置：[Google AI Studio](https://aistudio.google.com) → Get API key → 选项目 `gen-lang-client-0049394641`

端点格式：
```
https://aiplatform.googleapis.com/v1/publishers/google/models/{MODEL}:{METHOD}?key={API_KEY}
```

注意：
- **不含**区域前缀（不是 `us-central1-aiplatform.googleapis.com`）
- **不含**项目 ID
- Python 必须用 `subprocess + curl`（见下方说明）

### ADC（视频生成）

视频生成需要 `google-genai` SDK + ADC：

```bash
pip install --upgrade google-genai
gcloud auth application-default login
```

---

## 代码示例

### 文本生成

```python
import subprocess, json

API_KEY = "YOUR_API_KEY"

def generate_text(prompt, model="gemini-3.1-flash-lite-preview"):
    url = f"https://aiplatform.googleapis.com/v1/publishers/google/models/{model}:streamGenerateContent?key={API_KEY}"
    payload = json.dumps({
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 1, "topP": 0.95, "maxOutputTokens": 1024}
    })
    result = subprocess.run(
        ["curl", "-s", "-X", "POST", url, "-H", "Content-Type: application/json", "-d", payload],
        capture_output=True, text=True
    )
    chunks = json.loads(result.stdout)
    text = ""
    for chunk in chunks:
        candidates = chunk.get("candidates", [])
        if candidates and candidates[0].get("content", {}).get("parts"):
            text += candidates[0]["content"]["parts"][0].get("text", "")
    return text
```

### 图像生成（Imagen 3）

```python
import subprocess, json, base64

API_KEY = "YOUR_API_KEY"

def generate_image_imagen(prompt, output_path="output.png"):
    url = f"https://aiplatform.googleapis.com/v1/publishers/google/models/imagen-3.0-generate-001:predict?key={API_KEY}"
    payload = json.dumps({
        "instances": [{"prompt": prompt}],
        "parameters": {"sampleCount": 1}
    })
    result = subprocess.run(
        ["curl", "-s", "-X", "POST", url, "-H", "Content-Type: application/json", "-d", payload],
        capture_output=True, text=True
    )
    data = json.loads(result.stdout)
    img_bytes = base64.b64decode(data["predictions"][0]["bytesBase64Encoded"])
    with open(output_path, "wb") as f:
        f.write(img_bytes)
    return output_path
```

### 图像生成（Gemini，支持复杂图文指令）

```python
import subprocess, json, base64

API_KEY = "YOUR_API_KEY"

def generate_image_gemini(prompt, output_path="output.png", model="gemini-3.1-flash-image-preview"):
    url = f"https://aiplatform.googleapis.com/v1/publishers/google/models/{model}:generateContent?key={API_KEY}"
    payload = json.dumps({
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]}
    })
    result = subprocess.run(
        ["curl", "-s", "-X", "POST", url, "-H", "Content-Type: application/json", "-d", payload],
        capture_output=True, text=True
    )
    data = json.loads(result.stdout)
    for part in data["candidates"][0]["content"]["parts"]:
        if "inlineData" in part:
            img_bytes = base64.b64decode(part["inlineData"]["data"])
            with open(output_path, "wb") as f:
                f.write(img_bytes)
            return output_path
```

### 视频生成（Veo 3.1）

费用：**$0.20/秒**，8 秒视频约 $1.60。

```python
import time
from google import genai
from google.genai import types

def generate_video(prompt, output_path="output.mp4", duration_seconds=8):
    client = genai.Client(vertexai=True, project="gen-lang-client-0049394641", location="us-central1")
    source = types.GenerateVideosSource(prompt=prompt)
    config = types.GenerateVideosConfig(
        aspect_ratio="16:9",
        number_of_videos=1,
        duration_seconds=duration_seconds,
        generate_audio=False,
        resolution="720p",
    )
    operation = client.models.generate_videos(model="veo-3.1-generate-001", source=source, config=config)
    while not operation.done:
        time.sleep(10)
        operation = client.operations.get(operation)
    video = operation.result.generated_videos[0].video
    with open(output_path, "wb") as f:
        f.write(video.video_bytes)
    return output_path
```

---

## 重要：Python 必须用 subprocess + curl

Python 的 `requests` / `urllib` 走 HTTP/1.1，会被路由到项目默认区域（`asia-southeast1`），导致 404。`curl` 走 HTTP/2，路由到全局 Express Mode 服务器，正常返回。**视频生成除外，用 SDK 即可。**

---

## 不可用功能

- **音乐生成（lyria-002）**：Express Mode 下路由到区域服务器，404，无法使用。

---

## 失败尝试记录（历史参考）

### 旧项目 `project-3e8c121d-6525-443b-a84` 完全不可用

该项目 Vertex AI Publisher Model 公开 REST API 访问权限未激活（Google 后端项目级限制）。尝试过：

- 旧版 `vertexai` SDK + `gemini-1.5-flash` → 404
- 新版 `google-genai` SDK + ADC → 404
- 遍历多个区域（us-central1、europe-west1 等）→ 全部 404
- API Key 认证（`AIzaSy...` 格式）→ 401，Vertex AI 不支持标准 API Key
- 检查计费/IAM/API 启用状态均正常，问题在 Google 后端

**根本原因：** 项目权限问题，改用 AI Studio 项目 `gen-lang-client-0049394641` 解决。

### 模型名变更

- `gemini-2.5-flash-lite` → 已失效，替换为 `gemini-3.1-flash-lite-preview`
- `gemini-2.5-flash` 仍可用
