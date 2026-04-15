import os
import subprocess
import json
import base64
import time
from google import genai
from google.genai import types

# Vertex AI Express Mode API Key (from gen-lang-client-0049394641)
# 设置环境变量: export VERTEX_API_KEY="your_key"
API_KEY = os.environ["VERTEX_API_KEY"]
BASE_URL = "https://aiplatform.googleapis.com/v1/publishers/google/models"
PROJECT_ID = "gen-lang-client-0049394641"


def _curl(url, payload):
    result = subprocess.run(
        ["curl", "-s", "-X", "POST", url,
         "-H", "Content-Type: application/json",
         "-d", json.dumps(payload)],
        capture_output=True, text=True
    )
    return json.loads(result.stdout)


def generate_text(prompt, model="gemini-3.1-flash-lite-preview"):
    """文本生成，返回 (text, token_count)"""
    url = f"{BASE_URL}/{model}:streamGenerateContent?key={API_KEY}"
    chunks = _curl(url, {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 1, "topP": 0.95, "maxOutputTokens": 1024}
    })
    text = ""
    for chunk in chunks:
        candidates = chunk.get("candidates", [])
        if candidates and candidates[0].get("content", {}).get("parts"):
            text += candidates[0]["content"]["parts"][0].get("text", "")
    total = chunks[-1].get("usageMetadata", {}).get("totalTokenCount", "?")
    return text, total


def generate_image_imagen(prompt, output_path="output.png"):
    """Imagen 3 图像生成"""
    url = f"{BASE_URL}/imagen-3.0-generate-001:predict?key={API_KEY}"
    data = _curl(url, {
        "instances": [{"prompt": prompt}],
        "parameters": {"sampleCount": 1}
    })
    img_bytes = base64.b64decode(data["predictions"][0]["bytesBase64Encoded"])
    with open(output_path, "wb") as f:
        f.write(img_bytes)
    return output_path


def generate_image_gemini(prompt, output_path="output.png", model="gemini-3.1-flash-image-preview"):
    """Gemini 图像生成（支持更复杂的图文混合指令）"""
    url = f"{BASE_URL}/{model}:generateContent?key={API_KEY}"
    data = _curl(url, {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]}
    })
    for part in data["candidates"][0]["content"]["parts"]:
        if "inlineData" in part:
            img_bytes = base64.b64decode(part["inlineData"]["data"])
            with open(output_path, "wb") as f:
                f.write(img_bytes)
            return output_path
    raise RuntimeError("响应中未找到图片数据")


def generate_video(prompt, output_path="output.mp4", duration_seconds=8, model="veo-3.1-generate-001"):
    """视频生成（Veo 3.1），使用 ADC 认证，费用约 $0.20/秒"""
    client = genai.Client(vertexai=True, project=PROJECT_ID, location="us-central1")
    source = types.GenerateVideosSource(prompt=prompt)
    config = types.GenerateVideosConfig(
        aspect_ratio="16:9",
        number_of_videos=1,
        duration_seconds=duration_seconds,
        generate_audio=False,
        resolution="720p",
    )
    operation = client.models.generate_videos(model=model, source=source, config=config)
    while not operation.done:
        time.sleep(10)
        operation = client.operations.get(operation)
    video = operation.result.generated_videos[0].video
    with open(output_path, "wb") as f:
        f.write(video.video_bytes)
    return output_path


if __name__ == "__main__":
    text, tokens = generate_text("你好，请用中文介绍一下你自己。")
    print(text)
    print(f"\n[tokens: {tokens}]")
