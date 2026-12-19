import os
import time
import json
import base64
import urllib.request
import urllib.parse
import urllib.error
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

app = FastAPI()

os.makedirs("static", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")


class Query(BaseModel):
    text: str


@app.get("/")
def home():
    return {"status": "ChittiBackend is running"}


@app.post("/ask")
async def ask(query: Query, request: Request):
    user_text = query.text.strip()
    if not user_text:
        return {"reply": "Please say or type something.", "image_url": ""}

    lower_text = user_text.lower()
    hf_token = os.environ.get("HF_TOKEN", "").strip()

    image_keywords = (
        "generate an image", "generate image", "generate a ", "generate ",
        "create an image", "create image", "create a ",
        "make an image", "make a picture", "make a photo",
        "show me a picture", "show me an image",
        "draw ", "picture of", "photo of", "image of"
    )

    # 1. Image Generation (Pollinations Direct URL - zero key/payload errors)
    if any(k in lower_text for k in image_keywords):
        prompt = user_text
        for word in (
            "generate an image of", "generate image of", "create an image of",
            "create image of", "make an image of", "make a picture of",
            "show me a picture of", "show me an image of", "show me",
            "picture of", "photo of", "image of", "draw", "generate", "create"
        ):
            if word in lower_text:
                idx = lower_text.find(word)
                prompt = user_text[idx + len(word):].strip()
                break
        if not prompt:
            prompt = user_text

        encoded_prompt = urllib.parse.quote(prompt)
        img_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=512&height=512&nologo=true&seed={int(time.time())}"
        filename = f"img_{int(time.time())}.jpg"
        filepath = os.path.join("static", filename)

        try:
            req = urllib.request.Request(
                img_url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
            )
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = resp.read()
                if len(data) < 1000:
                    return {"reply": "Image server returned empty data.", "image_url": ""}
                with open(filepath, "wb") as f:
                    f.write(data)

            base_url = str(request.base_url).rstrip("/")
            if "onrender.com" in base_url and base_url.startswith("http://"):
                base_url = base_url.replace("http://", "https://", 1)

            return {
                "reply": f"Here is your image of {prompt}.",
                "image_url": f"{base_url}/static/{filename}"
            }
        except Exception as e:
            return {"reply": f"Image error: {str(e)}", "image_url": ""}

    # 2. Text Chat (Groq Free API - Llama 3.1 8B)
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not groq_key:
        return {"reply": "GROQ_API_KEY is missing in Render Environment.", "image_url": ""}

    try:
        chat_url = "https://api.groq.com/openai/v1/chat/completions"
        payload = json.dumps({
            "model": "openai/gpt-oss-20b",
            "messages": [
                {"role": "system", "content": "You are Chitti 2.0, a helpful, concise voice assistant."},
                {"role": "user", "content": user_text}
            ],
            "max_tokens": 250
        }).encode("utf-8")

        chat_req = urllib.request.Request(
            chat_url,
            data=payload,
            headers={
                "Authorization": f"Bearer {groq_key}",
                "Content-Type": "application/json",
                "User-Agent": "Mozilla/5.0"
            },
            method="POST"
        )
        with urllib.request.urlopen(chat_req, timeout=30) as response:
            res_json = json.loads(response.read().decode("utf-8"))
            ai_reply = res_json["choices"][0]["message"]["content"].strip()
            return {"reply": ai_reply, "image_url": ""}

    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        return {"reply": f"Chat error {e.code}: {err_body[:200]}", "image_url": ""}
    except Exception as e:
        return {"reply": f"Chat error: {str(e)}", "image_url": ""}
