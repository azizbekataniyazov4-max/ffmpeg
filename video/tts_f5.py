"""Natural voice-over with F5-TTS (Russian fine-tune) cloned from a reference recording.

Usage: python3 tts_f5.py <script.json> <ckpt.safetensors> <vocab.txt> <ref.wav> "<ref text>"
Lines may carry "f5" (text with + stress marks), "speed" and "seed".
Writes BUILD_DIR/vo.json in the same format as tts_vosk.py.
"""
import json, os, subprocess, sys, warnings
warnings.filterwarnings("ignore")
from f5_tts.api import F5TTS
import timeline as TL

script, ckpt, vocab, ref_wav, ref_text = sys.argv[1:6]
d = json.load(open(script))
os.makedirs(os.path.join(TL.BUILD, "vo"), exist_ok=True)
tts = F5TTS(model="F5TTS_v1_Base", ckpt_file=ckpt, vocab_file=vocab, device="cpu")
out = []
for sc in d["scenes"]:
    for i, l in enumerate(sc["lines"]):
        raw = os.path.join(TL.BUILD, "vo", f"{sc['id']}_{i}_raw.wav")
        fin = os.path.join(TL.BUILD, "vo", f"{sc['id']}_{i}.wav")
        tts.infer(ref_file=ref_wav, ref_text=ref_text, gen_text=l.get("f5", l["ru"]), file_wave=raw,
                  nfe_step=32, speed=l.get("speed", 1.0), seed=l.get("seed", 7), remove_silence=False)
        af = ("aresample=48000,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.06,areverse,"
              "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.12,areverse,"
              "highpass=f=70,acompressor=threshold=-18dB:ratio=2:attack=10:release=120,loudnorm=I=-16:TP=-1.5")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-af", af, "-ar", "48000", "-ac", "1", fin], check=True)
        dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", fin]))
        out.append({"scene": sc["id"], "i": i, "sp": l["sp"], "text": l["ru"], "file": fin, "dur": dur, "hold": l.get("hold", 0)})
        print(sc["id"], i, round(dur, 2), l["ru"], flush=True)
json.dump(out, open(os.path.join(TL.BUILD, "vo.json"), "w"), ensure_ascii=False, indent=1)
