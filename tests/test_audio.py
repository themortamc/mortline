"""El audio final tiene que caer en el estándar de reels (-16..-12 LUFS, pico <= -1) aun con voz muy dinámica."""
import json, subprocess, tempfile
from pathlib import Path
from mortline import video

with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    # voz sintética dinámica: tono modulado con picos fuertes y partes bajas
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    "sine=f=220:d=8,volume='0.05+0.9*lt(mod(t,1),0.08)':eval=frame", str(d / "voz.wav")], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(d / "voz.wav"), "-af",
                    "aresample=48000,acompressor=threshold=-26dB:ratio=4:attack=3:release=80:makeup=6", str(d / "c.wav")], check=True)
    video._normalizar(d / "c.wav", d / "n.wav")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(d / "n.wav"), "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    m = json.loads(r[r.rindex("{"):r.rindex("}") + 1])
    assert -16.0 <= float(m["input_i"]) <= -12.0 and float(m["input_tp"]) <= -1.0, m
print("audio estándar OK", m["input_i"], m["input_tp"])
