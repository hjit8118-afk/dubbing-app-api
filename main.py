from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import FileResponse
import asyncio
import edge_tts
from googletrans import Translator
from moviepy.editor import VideoFileClip, AudioFileClip
import os
import shutil

app = FastAPI()
translator = Translator()

VOICE_MAPPING = {
    "ne": "ne-NP-HemkalaNeural",
    "hi": "hi-IN-SwaraNeural",
    "en": "en-US-AnaNeural",
    "es": "es-ES-ElviraNeural",
    "fr": "fr-FR-DeniseNeural"
}

async def generate_audio(text, voice, output_path):
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(output_path)

@app.get("/")
def home():
    return {"status": "Auto Dubbing API is running successfully!"}

@app.post("/dub/")
async def dub_video(file: UploadFile = File(...), target_lang: str = Form(...)):
    video_path = f"temp_{file.filename}"
    with open(video_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    try:
        video = VideoFileClip(video_path)
        audio_path = "temp_audio.wav"
        video.audio.write_audiofile(audio_path, verbose=False, logger=None)
        
        sample_text = "Hello, welcome to this video." 
        translated = translator.translate(sample_text, dest=target_lang)
        
        selected_voice = VOICE_MAPPING.get(target_lang, "en-US-AnaNeural")
        output_audio_path = "dubbed_audio.mp3"
        
        await generate_audio(translated.text, selected_voice, output_audio_path)
        
        new_audio = AudioFileClip(output_audio_path)
        final_video = video.set_audio(new_audio)
        
        output_video_path = "final_dubbed_video.mp4"
        final_video.write_videofile(output_video_path, codec="libx264", audio_codec="aac", verbose=False, logger=None)
        
        return FileResponse(output_video_path, media_type="video/mp4", filename="dubbed_video.mp4")
        
    except Exception as e:
        return {"error": str(e)}
      
