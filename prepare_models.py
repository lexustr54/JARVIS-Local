"""One-time download for the speech models. Does not download or change Ollama."""
from pathlib import Path
from shutil import copy2
from huggingface_hub import snapshot_download,hf_hub_download
from voice import WHISPER,PIPER

def main():
    WHISPER.mkdir(parents=True,exist_ok=True)
    PIPER.parent.mkdir(parents=True,exist_ok=True)
    print("[1/2] Whisper small multilingual (Hugging Face)...",flush=True)
    if not all((WHISPER/name).is_file() for name in ("model.bin","config.json","tokenizer.json")):
        snapshot_download("Systran/faster-whisper-small",local_dir=str(WHISPER),
            allow_patterns=["model.bin","config.json","tokenizer.json","vocabulary.*","preprocessor_config.json","README.md"])
    else:print("Existing Whisper model preserved.",flush=True)
    assert (WHISPER/"model.bin").is_file() and (WHISPER/"tokenizer.json").is_file(),"Whisper model files are missing"
    print("[2/2] Turkish Piper voice (Hugging Face)...",flush=True)
    prefix="tr/tr_TR/dfki/medium/"
    if not (PIPER.is_file() and Path(str(PIPER)+".json").is_file()):
        for name in [PIPER.name,PIPER.name+".json","MODEL_CARD"]:
            file=hf_hub_download("rhasspy/piper-voices",prefix+name)
            copy2(file,PIPER.parent/name)
    else:print("Existing Piper model preserved.",flush=True)
    assert PIPER.is_file() and Path(str(PIPER)+".json").is_file(),"Piper model files are missing"
    print("Voice models installed. Runtime is offline.",flush=True)
if __name__=="__main__":main()
