# ADR 0010: Clips for fast scrollers: the reaction, the picture and a meme voice

- Status: accepted (2026-11-28)
- Context: after ADR 0009 the owner found the clips still "cringe" and too serious. They did not stop a
  fast scroller: the judge rated what was said like an editor would, the picture played no part in
  choosing the clips, and the hooks were correct but flat ("Đang lái xe thì gặp khối phân lớn").

## Decision

- **The judge rates what makes a scroller stop.**
  - Score high: a loud, real reaction (screaming, raging, choking with laughter, speechless), a fail
    ("toang", "nghiệp quật"), chaos or an absurd glitch, a line people would quote, the chat laughing
    together.
  - Score low: explaining, reading donations, talking to chat, settings, waiting, a story that needs
    the scenes before it.
  - `category` takes one of `fail`, `phan_ung`, `hon_loan`, `cau_noi`, `loi_game`, `khac`.
  - The caption reads like a friend sharing the clip in a group chat.
  - Measured with qwen2.5:14b: a calm settings-and-donation moment got 1; a car flying off with the
    chat at 4.2× got 9 (`fail`).
- **The picture weighs in when choosing the clips.**
  - The picture check also rates how much happens on screen (`SceneReport.action`, 0-10): 0-2 for a
    menu or a character standing, 9-10 for wild chaos.
  - The judge's ranking picks twice as many clips as asked for (`POOL_FACTOR`) for the check. Among
    those that show the game, the kept ones are ranked by `domain.clip_appeal`:
    - 0.6 × the judge's score + 0.4 × the action on screen;
    - the judge's score alone when the picture was not rated.
  - Cost: one more picture check per kept clip, about 8 s each.
- **Any GTA counts as the game.** gemma3 was trained before GTA VI came out and called a GTA VI
  stream "GTA V", 0.95 sure. Two GTA VI clips of a real stream would have been dropped.
  - The title already says GTA 6, so the check only has to catch another game or a menu.
  - A game name with "GTA" or "Grand Theft Auto" is the game, in code.
  - An empty answer (gemma3 in JSON mode, 2 calls in 12) is asked once more.
  - Measured on nine real clips: the eight GTA VI clips pass (two named "GTA V"), Tenebrae Lux is
    dropped.
- **Hooks in a Vietnamese meme voice.**
  - The writer is a meme page's admin teasing the streamer. A quote may end with "=)))" or one emoji.
  - The prompt has a slang list (lines starting with `~`: "toang", "báo thủ", "u là trời", "ét o ét"…).
    It asks for at most 1-2 slang words a hook, only when they fit the scene.
  - The prompt also has sentence frames with blanks ("Người chơi hệ <…>"), and each creative candidate
    must use a different style.
  - Slang lines may be used word for word. Every other line of the prompt is still rejected when
    copied whole.
  - New rules in code (`HookPolicy`), each seen in real answers:
    - a chat code (letters run into digits: "k2", "no1") is rejected;
    - a hook that repeats one word over half its length ("Đấy, đấy, đấy…") is rejected;
    - a quote without quotation marks gets them, with the laugh or emoji after them;
    - "=)))" is kept apart from the last word.
  - Jokes about sexual orientation are banned in the prompt and scored 0 by the selection prompt.
  - The fallback template is now "Xem đoạn này đi anh em =)))". It replaces "Khoảnh khắc cực căng của
    {streamer} 😱", a stock phrase.

## Consequences

- Hook bench (nine real clip contexts, twice each, qwen2.5:14b):
  - Good: `"Ôi zồi ôi" =)))`, `"Má, thằng l** kia bị kẹt à?" =)))`, "Ủa ai biểu đi đêm thế này".
  - Still weak: clips without speech whose chat says little. The model also still uses a chat word it
    does not know ("Sv khét lẹt").
- The model sometimes writes hooks that are too long; the policy rejects them.
- Hook quality is now limited by the 14B model. A larger model, or real hooks from the owner as the
  prompt's examples (the prompt can be overridden from the prompt directory), are the next steps.
- A scan of 3 clips checks the picture of about 6 clips instead of 3, about 25 s more.
