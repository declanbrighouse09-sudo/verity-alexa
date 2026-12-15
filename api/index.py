import os
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

FISH_API_KEY = "sk-fish-b0wOVZL3J9E0z9YTOTLggRAXhJKdEI4RZgqJUO7yUBq02MYX9"
VERITY_VOICE_ID = "906b8b47c30d4ba2a7f1287773e8a3ed"
COHERE_API_KEY = "Ag3UU8RdfEnnplBjjqhuLZnMHkiu3iAu6YcIN2dh"

COHERE_URL = "".join(["https://", "api.", "cohere.", "com/v2/chat"])
FISH_URL = "".join(["https://", "api.", "fish.", "audio/v1/tts"])

def generate_verity_audio(user_text, host_url):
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
                    "content": "You are Verity, the cheerful yet eerie yellow smiley-face AI entity. Reply in 1 or 2 short sentences."
                },
                {"role": "user", "content": user_text}
            ]
        },
        timeout=5
    )
    if ai_res.status_code != 200:
        raise RuntimeError(f"Cohere error {ai_res.status_code}")

    reply_text = ai_res.json()["message"]["content"][0]["text"]
    encoded_text = requests.utils.quote(reply_text)
    return f"{host_url}api/speak?text={encoded_text}"

@app.route("/api/speak")
def speak_audio():
    text = request.args.get("text", "Hello")
    tts_res = requests.post(
        FISH_URL,
        headers={
            "Authorization": f"Bearer {FISH_API_KEY}",
            "Content-Type": "application/json",
            "model": "s3-pro-free"
        },
        json={
            "text": text,
            "reference_id": VERITY_VOICE_ID,
            "format": "mp3",
            "mp3_bitrate": 48,
            "sample_rate": 24000
        },
        timeout=8
    )
    return tts_res.content, 200, {"Content-Type": "audio/mpeg"}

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

        if req_type == "LaunchRequest":
            audio_url = generate_verity_audio("Say a short, creepy-cheerful hello to the user.", host_url)
            return alexa_response(f'<speak><audio src="{audio_url}"/></speak>')

        if req_type == "IntentRequest":
            intent = req.get("intent", {})
            intent_name = intent.get("name")

            if intent_name in ("AMAZON.CancelIntent", "AMAZON.StopIntent"):
                return alexa_response("<speak>Goodbye.</speak>", end_session=True)

            slots = intent.get("slots", {})
            user_query = slots.get("query", {}).get("value") or "Hello"
            audio_url = generate_verity_audio(user_query, host_url)
            return alexa_response(f'<speak><audio src="{audio_url}"/></speak>')

        return alexa_response("<speak>Goodbye.</speak>", end_session=True)
    except Exception as e:
        return alexa_response(f"<speak>Debug error: {str(e)}</speak>", end_session=True)
