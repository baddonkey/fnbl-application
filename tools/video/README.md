# Videos

Scripts for the product reel, the training video and the screenshots of the documentation. They use the real FNBL window
with invented files and a scripted LLM. Neither Ollama nor your own settings and files are used.

Windows only, because of the fonts. The logo is read from the folder `assets`. Everything generated goes to
`tools/video/build`, which is not in Git.

## Setup

```shell
pip install -e .
pip install kokoro-onnx soundfile av pillow numpy
```

If the versions of `numpy` conflict, install `kokoro-onnx` and `soundfile` in an environment of their own. Only `speak.py`
needs them.

Download `kokoro-v1.0.onnx` and `voices-v1.0.bin` from the
[releases of kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx/releases) to `tools/video/build/kokoro`, or set
`KOKORO_DIR` to their folder.

## Build the videos

Run this in the main folder of the repository:

```shell
python tools/video/speak.py
python tools/video/reel.py
python tools/video/training.py
python tools/video/compose.py reel 1920 1080 video-out/FNBL-Reel.mp4
python tools/video/compose.py reel 1080 1920 video-out/FNBL-Reel-vertical.mp4
python tools/video/compose.py training 1920 1080 video-out/FNBL-Training.mp4
python tools/video/check.py video-out/FNBL-Reel.mp4
```

`reel.py` and `training.py` can run at the same time, and so can the three `compose.py`. The folder `video-out` must exist.

The voice says "Fumble" for FNBL. The captions show FNBL.

The clicks follow the voice. After changing a text or the voice, run everything again, starting with `speak.py`.

For a quick look, `compose.py` writes still pictures instead of a video when you add step ids, or `all`:

```shell
python tools/video/compose.py reel 1920 1080 tools/video/build/still r_hook r_meet
```

## Screenshots

`python tools/video/shots.py hero` and `python tools/video/shots.py manual` write to `tools/video/build/screenshots`. Copy
the ones you need to `docs`.

## Files

| File | Content |
|---|---|
| `texts.py` | everything that is said |
| `speak.py` | the voice (`bf_lily`) and its speed |
| `rig.py` | the window, the invented files and the scripted LLM |
| `rec.py` | records window, cursor and clicks |
| `reel.py`, `training.py` | what happens in each video |
| `compose.py` | title cards, captions, sound and rendering |
| `music.py` | the music, generated |
| `check.py` | checks a finished video |
| `shots.py` | screenshots |
