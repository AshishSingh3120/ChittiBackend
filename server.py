from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import urllib.parse
import urllib.request
import urllib.error
import os
import time

app = FastAPI()

os.makedirs("static", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

class AskRequest(BaseModel):
    text: str

@app.get("/")
def home():
    return {"status": "Chitti 2.0 backend is live"}

@app.post("/ask")
def ask(req: AskRequest, request: Request):
    user_text = req.text.strip()
    lower_text = user_text.lower()

    image_keywords = (
        "generate", "create", "draw", "make an image", "make a picture",
        "show me", "picture of", "photo of", "image of", "img of"
    )

    # 1. Image Generation (Hugging Face Router - FLUX.1-schnell-Free)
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

        hf_token = os.environ.get("HF_TOKEN", "")
        if not hf_token:
            return {"reply": "HF_TOKEN is not set in Render Environment.", "image_url": ""}

        hf_url = "https://router.huggingface.co/together/v1/images/generations"
        filename = f"img_{int(time.time())}.jpg"
        filepath = os.path.join("static", filename)

        try:
            import json
            import base64
            payload = json.dumps({
                "model": "black-forest-labs/FLUX.1-schnell",
                "prompt": prompt,
                "width": 512,
                "height": 512,
                "steps": 4,
                "response_format": "b64_json"
            }).encode("utf-8")
            img_req = urllib.request.Request(
                hf_url,
                data=payload,
                headers={
                    "Authorization": f"Bearer {hf_token}",
                    "Content-Type": "application/json",
                    "User-Agent": "Mozilla/5.0"
                },
                method="POST"
            )
            with urllib.request.urlopen(img_req, timeout=45) as response:
                res_json = json.loads(response.read().decode("utf-8"))
                img_bytes = base64.b64decode(res_json["data"][0]["b64_json"])
                with open(filepath, "wb") as f:
                    f.write(img_bytes)

            base_url = str(request.base_url).rstrip("/")
            if "onrender.com" in base_url and base_url.startswith("http://"):
                base_url = base_url.replace("http://", "https://", 1)

            return {
                "reply": f"Here is your image of {prompt}.",
                "image_url": f"{base_url}/static/{filename}"
            }
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")
            return {"reply": f"Image error {e.code}: {err_body[:300]}", "image_url": ""}
        except Exception as e:
            return {"reply": f"Failed to generate image: {str(e)}", "image_url": ""}
   # 2. Real AI Text Reply
    try:
        prompt = urllib.parse.quote(user_text)
        url = f"https://text.pollinations.ai/{prompt}?model=openai/gpt-4o-mini"
        text_req = urllib.request.Request(url, headers={"User-Agent": "curl/8.0"})
        with urllib.request.urlopen(text_req, timeout=25) as response:
            ai_reply = response.read().decode("utf-8").strip()

        return {"reply": ai_reply, "image_url": ""}
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8", errors="ignore")
        return {"reply": f"AI error {e.code}: {error_body[:150]}", "image_url": ""}
    except Exception as e:
        return {"reply": f"AI error: {str(e)}", "image_url": ""}