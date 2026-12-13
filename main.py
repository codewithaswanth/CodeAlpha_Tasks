import io
import requests
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from deep_translator import GoogleTranslator
from gtts import gTTS

app = FastAPI(title="CodeAlpha Language Translation Tool")


class TranslationRequest(BaseModel):
    text: str
    source: str = "auto"
    target: str = "hi"


class SpeechRequest(BaseModel):
    text: str
    lang: str = "hi"


@app.get("/")
def serve_home():
    return FileResponse("index.html")


@app.get("/languages")
def get_languages():
    # Returns all 130+ supported languages as {"Language Name": "code"}
    langs = GoogleTranslator().get_supported_languages(as_dict=True)
    return {name.title(): code for name, code in langs.items()}


@app.post("/translate")
def translate_text(request: TranslationRequest):
    src = request.source
    tgt = request.target

    if src == tgt:
        return {"translated_text": request.text}

    # 1. Try deep-translator GoogleTranslator
    try:
        translated = GoogleTranslator(source=src, target=tgt).translate(request.text)
        if translated and translated.strip().lower() != request.text.strip().lower():
            return {"translated_text": translated}
    except Exception:
        pass

    # 2. Try Google Translate direct endpoint (works for all 130+ languages)
    try:
        url = "https://translate.googleapis.com/translate_a/single"
        params = {
            "client": "gtx",
            "sl": src,
            "tl": tgt,
            "dt": "t",
            "q": request.text,
        }
        res = requests.get(url, params=params, timeout=10)
        res.raise_for_status()
        data = res.json()
        translated = "".join(part[0] for part in data[0] if part[0])
        if translated and translated.strip().lower() != request.text.strip().lower():
            return {"translated_text": translated}
    except Exception:
        pass

    # 3. Backup: MyMemory API
    try:
        mm_src = "en" if src == "auto" else src
        url = "https://api.mymemory.translated.net/get"
        params = {"q": request.text, "langpair": f"{mm_src}|{tgt}"}
        res = requests.get(url, params=params, timeout=10).json()

        main_text = res.get("responseData", {}).get("translatedText", "")
        if main_text and main_text.strip().lower() != request.text.strip().lower():
            return {"translated_text": main_text}

        for match in res.get("matches", []):
            candidate = match.get("translation", "")
            if candidate and candidate.strip().lower() != request.text.strip().lower():
                return {"translated_text": candidate}

        return {"translated_text": main_text}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Translation failed: {str(e)}")


@app.post("/speak")
def text_to_speech(request: SpeechRequest):
    try:
        tts = gTTS(text=request.text, lang=request.lang)
        audio_buffer = io.BytesIO()
        tts.write_to_fp(audio_buffer)
        audio_buffer.seek(0)
        return StreamingResponse(audio_buffer, media_type="audio/mpeg")
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"Voice audio is not supported for language code '{request.lang}'."
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Speech generation failed: {str(e)}")