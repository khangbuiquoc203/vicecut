# ADR 0009: Looking at the picture: the game check and the webcam overlay

- Status: accepted (2026-11-28)
- Context: three clips from one scan of a "GTA 6 #2" stream (pqUB-DF_9yA) showed three faults the
  speech and chat cannot reveal:
  - One clip was the menu of **another game** (Tenebrae Lux): the streamer switched games in the middle
    of the stream.
  - One clip stacked **a GTA VI character's face** (Jason, in a cut-scene) as the streamer's webcam. The
    stream had no webcam. The face search only looked inside the 20 s clip, where a cut-scene face
    stays put as a webcam does.
  - The **hooks** read as machine-written. One was made up from the video title ("Vợ ra tù…") for a
    clip in which the streamer says nothing. Another explained a chat abbreviation it did not
    understand ("Vì sao mọi người chỉ biết nói 'k2'?").

## Decision

- **The game check: a vision model looks at four frames of a clip** (port `SceneInspector`, adapter
  `VisionSceneInspector`, setting `ai.vision_model`, default `gemma3:12b` through the same
  OpenAI-compatible endpoint as the other models; empty means no check).
  - It answers whether the clip is GTA VI, how sure it is, which game it sees and one sentence about
    the picture.
  - A confident "no" (`SceneReport.shows_other_game`, confidence ≥ 0.6) drops the clip. In a past
    video's scan the best clips are checked in rank order until the number asked for pass, so a clip of
    another game gives its place to the next one. The checks run as one step, so the model is loaded
    once.
  - A check that cannot run (model missing, bad answer) lets the clip through, with a note in the job
    log.
  - Measured on the three clips: the other game's intro was told from the two GTA VI clips, at about
    8 s a clip once the model is loaded. The model's description gets details wrong now and then (it
    saw a dog that is not there), so the hook writer is told it is only context.
- **The webcam is the lasting box of edges around the face, found across moments far apart** (port
  `WebcamFinder`, adapter `OverlayWebcamFinder`, pure geometry in `webcam_overlay`).
  - A webcam is pasted at a fixed place, like a TV channel's logo: its border is an edge in almost
    every frame (≥ 80 %), while the game under it changes.
  - The finder reads nine frames spread over the footage of **every rated clip** of the video, before
    any clip is dropped. It keeps the face seen at the same place in at least half of them (YuNet), and
    the box of lasting edges that holds that face:
    - the box is at least twice the face's size and at most 30 % of the frame;
    - its outline is at least half a lasting edge;
    - lasting edges outside it cover at most 3 % of the frame. Otherwise it is a still scene, not an
      overlay.
  - The box is stored as shares of the frame (`domain.screen.Webcam`), so a box found on the 480p
    analysis copy fits the 1080p render. It is saved with the clip's hook context, so a re-render keeps
    the same layout.
  - The renderer no longer searches for faces. The top panel shows the box, less a 3 % border, cut to
    the panel's shape around the face.
  - No box means no webcam, and the clip gets the blurred background. A game face stacked as the
    streamer is worse than a missing webcam. A chroma-keyed webcam without a rectangle is not found;
    that is accepted for now.
  - Measured on the footage of four GTA VI videos: the framed webcam (two scans) and the rounded one
    were found in under 2.5 s; the two videos without a webcam gave none, including the Jason cut-scene
    on its own. The automatic center-crop layout (a large face) is gone. It is only available as a
    forced layout.
- **Hooks are grounded and short.**
  - The video title is no longer given to the hook writer.
  - The picture's description is given, marked as possibly wrong.
  - When the streamer says nothing, no quote is asked for.
  - The prompts ask for 3-8 words that sound like a viewer's comment, with every detail taken from the
    speech or the chat, no unexplained chat slang, and no machine-written openings ("Khi…", "POV:",
    "Vì sao…") or stock words. The two failed hooks are the prompt's own bad examples. The prompt has no
    good examples: the model copied one word for word.
  - A candidate is rejected in code when it repeats the prompt's text, when it is a title made of one
    viewer's chat message, or when it has no words. A quote the chat repeats is still welcome.
  - The selection prompt caps made-up details at 1 point and machine-written hooks at 3.

## Consequences

- One more model call per checked clip (about 8 s, plus loading the vision model once per scan). Two
  large models do not fit in 16 GB next to Whisper. The check runs as its own batched step, and the
  vision model is then unloaded (`keep_alive: 0`, `SceneInspector.release`). Without that, the final
  transcription of one clip ran out of GPU memory in the first real scan.
- Measured end to end on pqUB-DF_9yA (2026-11-28, the owner's settings): 3 clips in 461 s. The Tenebrae
  Lux clip was dropped by the check and the next best took its place. The Jason cut-scene clip got the
  blurred background.
- Hooks: on six real clip contexts, run twice each, clips with speech got short, grounded hooks ("Đấm
  nhau rồi!", "Ôi zồi ôi"). Copies of the prompt and of a single viewer's message are rejected in code.
  Clips without speech still get weak hooks, since their chat says too little.
- The webcam search adds about 2 s per scan.
- Amended by ADR 0010: the model called a GTA VI stream "GTA V" (0.95 sure), so any GTA it names is
  now the game. The check also rates how much happens on screen.
- Hook quality still depends on the language model. The style examples are a starting point; real hooks
  the owner likes can replace them (`hook_generate.txt` can be overridden from the prompt directory).
