import io 
import uuid
from datetime import datetime, timezone
from typing import List
from silero_vad import load_silero_vad, get_speech_timestamps
import torch
import nemo.collections.asr as nemo_asr
import librosa
from fastapi import FastAPI, UploadFile, File, Query
from pydantic import BaseModel

from lang_list import LANG_LIST

CLASSIFIER_ID="lid_vi_base"
MODEL_VERSION="2026-04-01"
SR=16000

def load_audio(file_data):
    (wav,_)=librosa.load(file_data, sr=SR, mono=True)
    wav=torch.from_numpy(wav)
    return wav

def _read_uploadfile(file):
    data=file.file.read()
    if not data:
        raise ValueError(f"Empty file {file.filename}")
    bio = io.BytesIO(data)
    return bio

class LabelOut(BaseModel):
    language: str 
    accent: str 
    speaker_id_local: str 
    start_time: float
    end_time: float
    score: float

class ResultOut(BaseModel):
    media_file_id: str
    classifier_id: str
    model_version:str 
    run_id: str
    classifier_type: str 
    labels: List[LabelOut]
    created_at: str 


app= FastAPI(title="LID API", version="1.0.0")
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

vad_model = load_silero_vad()
model = nemo_asr.models.EncDecSpeakerLabelModel.from_pretrained(model_name="langid_ambernet")
model = model.to(device)
model.eval()

@app.post("/detect", response_model=List[ResultOut])
@torch.inference_mode()
def detect(
    files:List[UploadFile] =File(...,description="wav audio files"),
    classifier_id=Query(CLASSIFIER_ID),
    model_version=Query(MODEL_VERSION)
):
    run_id=f"{classifier_id}_{datetime.now(timezone.utc).strftime('%Y%m%d')}_{uuid.uuid4().hex[:3]}"
    created_at= datetime.now(timezone.utc).isoformat().replace("+00:00","Z")
    waveforms=[]
    audio_ids=[]
    results=[]
    for f in files:
        filebytes=_read_uploadfile(f)
        wav=load_audio(filebytes)
        waveforms.append(wav)
        audio_ids.append(f.filename or f"audio_{uuid.uuid4().hex[:8]}")
    
    for idw, w in enumerate(waveforms):
        label_items=[]
        speech_timestamps = get_speech_timestamps(
        w,
        vad_model,
        sampling_rate=16000
    )
        for seg in speech_timestamps:
            start_sec = seg['start'] / SR
            end_sec = seg['end'] / SR
            speech_chunk = w[seg['start']:seg['end']]
            input_signal = torch.tensor(speech_chunk, dtype=torch.float32).unsqueeze(0)   # shape: [1, T]
            input_signal_length = torch.tensor([input_signal.shape[1]], dtype=torch.int64)  # shape: [1]
            with torch.no_grad():
                output = model(input_signal=input_signal, input_signal_length=input_signal_length)
            probs = torch.softmax(output[0], dim=-1)
            score_val = torch.max(probs).item()
            idx = torch.argmax(probs).item()
          
            code, name = LANG_LIST[idx][1], LANG_LIST[idx][2]
 
            label_items.append(
                    LabelOut(
                            language= code,
                            accent= code,
                            speaker_id_local= "",
                            start_time=float(round(start_sec,3)),
                            end_time=float(round(end_sec,3)),   
                            score= float(round(score_val,4))
                    )
                )
        results.append(
            ResultOut(
                media_file_id=audio_ids[idw],
                classifier_id=classifier_id,
                model_version=model_version,
                run_id=run_id,
                classifier_type="lid",
                labels=label_items,
                created_at=created_at,
            )
        )

    return results




#push github and send