import os
import uuid
import asyncio
import edge_tts
import whisper
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from googletrans import Translator
from moviepy.editor import VideoFileClip, AudioFileClip
from scipy.io import wavfile
import numpy as np

app = FastAPI()
translator = Translator()

# Whisper Model (भिडियोको बोली सुन्न र बुझ्न)
stt_model = whisper.load_model("base")

# आवाजको Pitch र Frequency अनुसार Male/Female/Child AI Voice छान्ने Mappings
VOICES = {
    "ne": {"male": "ne-NP-SagarVoice", "female": "ne-NP-HemkalaNeural", "child": "ne-NP-HemkalaNeural"},
    "en": {"male": "en-US-ChristopherNeural", "female": "en-US-AriaNeural", "child": "en-US-AnaNeural"},
    "hi": {"male": "hi-IN-MadhurNeural", "female": "hi-IN-SwaraNeural", "child": "hi-IN-SwaraNeural"},
    "es": {"male": "es-ES-AlvaroNeural", "female": "es-ES-ElviraNeural", "child": "es-ES-ElviraNeural"},
    "fr": {"male": "fr-FR-HenriNeural", "female": "fr-FR-DeniseNeural", "child": "fr-FR-DeniseNeural"}
}

def detect_voice_type(audio_path):
    """भिडियोको अडियो एनालाइज गरेर आवाज Male, Female वा Child/Kid हो भनी पत्ता लगाउने"""
    try:
        sample_rate, data = wavfile.read(audio_path)
        if len(data.shape) > 1:
            data = data.mean(axis=1) # Stereo to Mono
        
        # Pitch Frequency Analysis
        fft_spectrum = np.fft.rfft(data)
        freq = np.fft.rfftfreq(len(data), d=1/sample_rate)
        amp = np.abs(fft_spectrum)
        
        peak_freq = freq[np.argmax(amp)]
        
        # Pitch को आधारमा वर्ग छुट्याउने
        if peak_freq > 250:
            return "child"    # उच्च Pitch = बच्चा
        elif peak_freq > 165:
            return "female"   # मध्यम Pitch = केटी/महिला
        else:
            return "male"     # कम Pitch = केटा/पुरुष
    except:
        return "female"      # Default fallback

@app.get("/")
def home():
    return {"status": "Smart AI Video Dubbing System with Voice Gender & Child Detection is Live!"}

@app.post("/dub/")
async def dub_video(file: UploadFile = File(...), target_lang: str = Form("ne")):
    unique_id = str(uuid.uuid4())[:8]
    input_video_path = f"temp_{unique_id}.mp4"
    extracted_audio_path = f"temp_{unique_id}.wav"
    dubbed_audio_path = f"dubbed_{unique_id}.mp3"
    final_video_path = f"final_{unique_id}.mp4"

    try:
        # १. भिडियो फाइल सेभ गर्ने
        with open(input_video_path, "wb") as f:
            f.write(await file.read())

        # २. भिडियोबाट Audio निकाल्ने
        video = VideoFileClip(input_video_path)
        video.audio.write_audiofile(extracted_audio_path, logger=None)

        # ३. Whisper AI ले भिडियोको बोली सुनेर टेक्स्टमा बदल्ने (Speech-to-Text)
        stt_result = stt_model.transcribe(extracted_audio_path)
        detected_text = stt_result.get("text", "")

        if not detected_text.strip():
            detected_text = "Hello, welcome to this video."

        # ४. आवाज बच्चा, महिला वा पुरुष के हो पहिचान गर्ने
        speaker_type = detect_voice_type(extracted_audio_path)

        # ५. टेक्स्टलाई रोजिएको भाषामा Translate गर्ने
        translated = translator.translate(detected_text, dest=target_lang)
        translated_text = translated.text

        # ६. पहिचान भएको आवाजबमोजिमको सही AI Voice रोज्ने
        lang_voices = VOICES.get(target_lang, VOICES["en"])
        selected_voice = lang_voices.get(speaker_type, lang_voices["female"])

        # ७. नयाँ डबिङ आवाज Generate गर्ने
        communicate = edge_tts.Communicate(translated_text, selected_voice)
        await communicate.save(dubbed_audio_path)

        # ८. नयाँ आवाज र भिडियो Merge गर्ने
        new_audio = AudioFileClip(dubbed_audio_path)
        final_video = video.set_audio(new_audio)
        final_video.write_videofile(final_video_path, codec="libx264", audio_codec="aac", logger=None)

        video.close()
        new_audio.close()

        return FileResponse(final_video_path, media_type="video/mp4", filename=f"dubbed_{target_lang}.mp4")

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    finally:
        # Temporary files सफा गर्ने
        for p in [input_video_path, extracted_audio_path, dubbed_audio_path]:
            if os.path.exists(p):
                os.remove(p)