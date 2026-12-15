import os
import re
import io
import wave
import requests
import lameenc
from flask import Flask, request, jsonify

app = Flask(__name__)

FISH_API_KEY = "sk-fish-b0wOVZL3J9E0z9YTOTLggRAXhJKdEI4RZgqJUO7yUBq02MYX9"
VERITY_VOICE_ID = "906b8b47c30d4ba2a7f1287773e8a3ed"
COHERE_API_KEY = "Ag3UU8RdfEnnplBjjqhuLZnMHkiu3iAu6YcIN2dh"

COHERE_URL = "".join(["https://", "api.", "cohere.", "com/v2/chat"])
FISH_URL = "".join(["https://", "api.", "fish.", "audio/v1/tts"])

def generate_verity_response(user_text, host_url):
    ai_res = requests.post(
        COHERE_URL,
        headers={
            "Authorization": f"Bearer {COHERE_API_KEY}",
            "Content-Type": "application/json"
        },
        json={
            "model": "command-a-03-2025",
            "messages": [
                {
                    "role": "system",
                    "content": "You are Verity, the cheerful yet eerie yellow smiley-face AI entity. Reply in 1 short sentence with plain words only and no emojis."
                },
                {"role": "user", "content": user_text}
            ]
        },
        timeout=5
    )
    if ai_res.status_code != 200:
        raise RuntimeError(f"Cohere error {ai_res.status_code}")

    reply_text = ai_res.json()["message"]["content"][0]["text"]
    clean_text = re.sub(r'[^\w\s.,!?\'"-]', '', reply_text).strip()
    encoded_text = requests.utils.quote(clean_text)
    return f'<speak><audio src="{host_url}api/speak?text={encoded_text}"/></speak>'

@app.route("/api/speak")
def speak_audio():
    text = request.args.get("text", "Hello friend.")
    tts_res = requests.post(
        FISH_URL,
        headers={
            "Authorization": f"Bearer {FISH_API_KEY}",
            "Content-Type": "application/json",
            "model": "s2.1-pro-free"
        },
        json={
            "text": text,
            "reference_id": VERITY_VOICE_ID,
            "format": "wav",
            "sample_rate": 24000
        },
        timeout=8
    )
    if tts_res.status_code != 200:
        return f"Fish error {tts_res.status_code}: {tts_res.text}", tts_res.status_code

    with wave.open(io.BytesIO(tts_res.content), "rb") as wf:
        channels = wf.getnchannels()
        sample_rate = wf.getframerate()
        pcm_data = wf.readframes(wf.getnframes())

    encoder = lameenc.Encoder()
    encoder.set_bit_rate(48)
    encoder.set_in_sample_rate(sample_rate)
    encoder.set_channels(channels)
    encoder.set_quality(5)
    mp3_bytes = encoder.encode(pcm_data) + encoder.flush()

    return bytes(mp3_bytes), 200, {
        "Content-Type": "audio/mpeg",
        "Content-Length": str(len(mp3_bytes)),
        "Cache-Control": "public, max-age=3600"
    }

def alexa_response(ssml_text, end_session=False):
    return jsonify({
        "version": "1.0",
        "response": {
            "outputSpeech": {
                "type": "SSML",
                "ssml": ssml_text
            },
            "reprompt": {
                "outputSpeech": {
                    "type": "SSML",
                    "ssml": ssml_text
                }
            },
            "shouldEndSession": end_session
        }
    })

@app.route("/", defaults={"path": ""}, methods=["POST"])
@app.route("/<path:path>", methods=["POST"])
def invoke_skill(path):
    try:
        data = request.get_json(silent=True) or {}
        req = data.get("request", {})
        req_type = req.get("type")
        host_url = request.url_root.replace("http://", "https://")

        if req_type == "IntentRequest":
            intent = req.get("intent", {})
            intent_name = intent.get("name")

            if intent_name in ("AMAZON.CancelIntent", "AMAZON.StopIntent"):
                return alexa_response("<speak>Goodbye.</speak>", end_session=True)

            slots = intent.get("slots", {})
            user_query = slots.get("query", {}).get("value") or "Say something creepy and cheerful."
            return alexa_response(generate_verity_response(user_query, host_url))

        return alexa_response(generate_verity_response("Say a short, creepy-cheerful hello to the user.", host_url))
    except Exception as e:
        return alexa_response(f"<speak>Debug error: {str(e)}</speak>", end_session=True)
