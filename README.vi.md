# ViceCut 🎬

[English](README.md) · **Tiếng Việt**

AI tự host cho thị trường Việt Nam: **chỉ tìm khoảnh khắc GTA 6 (GTA VI) của streamer và YouTuber Việt → cắt video dọc 9:16 có phụ đề tiếng Việt → đăng lên TikTok.** Tên ViceCut gợi Vice City.

- 🔎 **Video GTA 6 của người Việt**: các buổi live đã kết thúc và video tải lên của kênh bạn theo dõi, thêm (tuỳ chọn) tìm video GTA 6 / GTA VI tiếng Việt trong tuần trên trang **Discover**. Video không phải tiếng Việt hoặc không nói về GTA 6 thì bỏ qua. Mỗi video chỉ quét một lần.
- ⚡ **Tìm khoảnh khắc từ nhiều tín hiệu**: chat replay (chat bùng nổ so với mức nền, từ "hype" như `vãi`, `=))`), mốc thời gian trong bình luận, đường "Most replayed" của YouTube, độ to âm thanh, và khi không có chat thì **đọc lời của streamer** để tìm đoạn phản ứng, fail, câu nói hài. Chỉ tải các đoạn được chọn, không bao giờ tải cả video.
- 🧠 **AI chọn, cắt và viết**: Whisper chép lời, LLM local (Ollama) cắt đúng khoảnh khắc, chấm 0–10, viết hook, caption, hashtag giọng meme Việt; model nhìn hình kiểm tra clip đúng là GTA. Mặc định khoảng 5 clip dài 30–45 giây cho mỗi giờ video.
- 📱 **Render 9:16 tự động**: khung webcam ở trên khi video có webcam, gameplay ở dưới hoặc nền mờ; phụ đề tô từng chữ, hook, ghi nguồn streamer, chuẩn hoá âm lượng −14 LUFS. Dùng NVENC khi GPU hỗ trợ.
- 🎥 **Ghi livestream (mặc định tắt)**: vẫn có thể ghi live vào ring buffer và cắt theo chat ngay khi đang live (`live.enabled`).
- 📤 **Đăng TikTok (thử nghiệm)** bằng 1 trong 3 chế độ: trình duyệt (Playwright, tài khoản bạn tự đăng nhập), API chính thức, hoặc dry-run (mặc định, chỉ ghi file).
- `scan-vod`: cắt clip từ một video hoặc buổi live đã kết thúc.

## Cài đặt (máy local)

Yêu cầu: Python ≥ 3.12, ffmpeg, (khuyên dùng) Ollama, font có dấu tiếng Việt (Noto Sans).

```bash
git clone https://github.com/khangbuiquoc203/vicecut.git && cd vicecut
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
playwright install chromium          # chỉ cần cho chế độ đăng bằng trình duyệt
ollama pull qwen2.5:7b-instruct      # LLM local chấm điểm + viết caption tiếng Việt

vicecut init                        # tạo config.toml + thư mục data/ + database
```

Mở `config.toml`, sửa `[[watchlist]]` thành các kênh bạn muốn theo dõi và `[publish] accounts`.

### Windows + GPU NVIDIA

```powershell
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -e ".[dev,gpu]"   # gpu = cuBLAS/cuDNN cho Whisper
winget install --id DenoLand.Deno -e --source winget                # yt-dlp cần deno để tải video YouTube
winget install --id Ollama.Ollama -e --source winget
. .\scripts\env.ps1      # mỗi terminal mới: kích hoạt venv, thêm deno/CUDA vào PATH, ép UTF-8
```

Trong `config.toml` → `[transcribe]`: `device = "cuda"`, `compute_type = "float16"`,
`model = "kiendt/PhoWhisper-large-ct2"` (PhoWhisper của VinAI, chép tiếng Việt chính xác nhất khi
A/B với `large-v3-turbo` và EraX-WoW-Turbo). `vocabulary` = tên riêng/tiếng lóng giúp Whisper viết đúng.

### Cấu hình chất lượng cao nhất (chậm hơn, GPU 16 GB)

```powershell
uv pip install --python .venv\Scripts\python.exe torch torchaudio --index-url https://download.pytorch.org/whl/cu128
uv pip install --python .venv\Scripts\python.exe -e ".[dev,gpu,quality]"
ollama pull qwen2.5:14b-instruct
ollama pull gemma3:12b
```

```toml
[transcribe]
secondary_models = ["large-v3-turbo"]   # bản chép thứ 2 (âm thanh gốc) để AI so chéo
vocal_isolation = "alternative"         # thêm bản chép trên giọng đã tách (Demucs) để AI so chéo
[judge]
model = "gemma3:12b"                    # tiêu đề + caption hấp dẫn nhất (A/B)
[subtitles]
model = "qwen2.5:14b-instruct"          # sửa lỗi + chia dòng phụ đề tốt nhất (A/B)
[render]
font = "Be Vietnam Pro ExtraBold"
fonts_dir = "assets/fonts"
```

Luồng mỗi clip: PhoWhisper (âm thanh gốc, lấy timestamp) + PhoWhisper (giọng đã tách) + turbo →
AI biên tập (sửa lỗi bằng cách so 3 bản, chia dòng theo nghĩa, che từ thô tục) → lọc từ thô tục cố
định → AI viết 5 phương án tiêu đề → lọc (độ dài, chung chung, chép ví dụ) → AI chọn + tô màu từ khoá
→ render (tiêu đề pop-in đặt theo layout để không che mặt streamer).

## Dùng thử trong 5 phút (không đăng gì)

```bash
vicecut discover                                   # xem livestream Việt đang phát
vicecut scan-vod "https://www.youtube.com/watch?v=<id buổi live cũ>" --max-clips 3 --no-publish
ls data/clips/                                      # clip 9:16 đã render
```

## Chạy tự động

```bash
vicecut run          # tìm live → ghi + đọc chat → cắt → chấm → render → xếp hàng → đăng
vicecut queue        # xem hàng đợi (HELD = chờ duyệt, QUEUED = chờ tới lượt, FAILED)
vicecut approve <id> # duyệt clip từ kênh AI tự tìm thấy
vicecut status       # thống kê
```

Mặc định `publish.mode = "dry_run"`: clip và caption được ghi vào `data/dry-run/<tài khoản>/`. Xem thử vài ngày rồi mới bật đăng thật.

## Đăng lên TikTok

### Cách 1: trình duyệt (`mode = "browser"`), đăng công khai được ngay

```bash
vicecut tiktok-login main     # mở Chrome, bạn tự đăng nhập TikTok, xong nhấn Enter
```
Phiên đăng nhập được lưu trong `data/browser-profiles/main/`. Mỗi tài khoản trong `accounts` cần login một lần. Nếu TikTok đổi giao diện, sửa selector trong `[tiktok_browser] selectors`, không cần sửa code.

⚠️ Tự động hoá trình duyệt có thể vi phạm điều khoản TikTok, và tài khoản có thể bị hạn chế hoặc khoá. Code không giả lập vân tay trình duyệt hay vượt captcha. Hãy giữ tần suất thấp (mặc định 6 bài/ngày, cách nhau 90 phút).

### Cách 2: API chính thức (`mode = "official"`)

1. Tạo app trên developers.tiktok.com, bật **Login Kit** + **Content Posting API (Direct Post)**, thêm redirect URI `http://localhost:8765/callback`.
2. Ghi `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET` vào `.env`.
3. `vicecut tiktok-auth main`, rồi cấp quyền trên trình duyệt.

Lưu ý: **app chưa qua audit của TikTok chỉ đăng được ở chế độ riêng tư (SELF_ONLY)**. Code tự hạ quyền riêng tư xuống mức TikTok cho phép. Sau khi app qua audit, bài sẽ đăng công khai. `post_mode = "inbox"` gửi bản nháp vào app TikTok để bạn tự bấm Đăng.

## ViceCut Studio (giao diện web)

Giao diện web bằng tiếng Anh; nội dung clip (hook, phụ đề, caption, hashtag) vẫn là tiếng Việt.

```bash
# bản wheel build bằng `python scripts/build_release.py` đã kèm sẵn giao diện (không cần Node.js để cài)
vicecut serve                  # dữ liệu thật → http://127.0.0.1:8080
vicecut serve --demo           # dữ liệu giả lập, không gọi YouTube/Ollama/TikTok
```

Các màn hình: Dashboard, Live, Clips (duyệt, sửa caption), Publishing, Streamers, Discover (gợi ý kênh),
TikTok accounts, Jobs, Settings (toàn bộ cấu hình, lưu trong database, áp dụng ngay khi engine đang chạy).
Engine bật/tắt ở thanh trên cùng.

**Bảo vệ bằng mật khẩu.** Mặc định Studio chỉ nghe trên `127.0.0.1`. Muốn mở ra mạng (hoặc chạy Docker) phải
đặt mật khẩu trước, nếu không server từ chối khởi động:

```bash
vicecut set-password           # hoặc đặt biến môi trường VICECUT_PASSWORD, hoặc Settings > System
vicecut serve --host 0.0.0.0
```

Phát triển giao diện từ mã nguồn: xem [CONTRIBUTING.md](CONTRIBUTING.md).

## Hook (dòng chữ 2–4 giây đầu clip)

Hook là **câu hài nhất của chính clip**: trích nguyên văn câu streamer nói ngay trước lúc chat bùng nổ,
hoặc một title tự sáng tác. AI sinh 6 ứng viên (3 trích dẫn + 3 sáng tác), `HookPolicy` loại câu sai luật
(quá dài, có link/@/#, nhiều emoji, câu trích không có trong transcript), rồi AI chấm độ hài để chọn.
Không có AI thì dùng câu thoại ngay trước spike. Cấu hình ở mục `[hook]`; prompt nằm trong
`src/vicecut/adapters/llm/prompts/` (đổi được qua `hook.prompt_dir`, không cần sửa code).

```bash
vicecut hooks-eval --clips 5     # chạy trên tests/fixtures/hooks + 5 clip gần nhất → out/hook_eval.html
vicecut rehook <clip_id>         # viết lại hook + render lại một clip chưa đăng
vicecut rehook --all-pending     # mọi clip chưa đăng
```

## Docker (self-host 24/7)

```bash
git clone https://github.com/khangbuiquoc203/vicecut.git && cd vicecut
cp .env.example .env            # mở .env và đặt VICECUT_PASSWORD (mật khẩu dài)
docker compose up -d            # Studio: http://127.0.0.1:8080
```
Mở Studio, đăng nhập bằng mật khẩu đó rồi làm theo trình hướng dẫn (kiểm tra hệ thống, tải model AI có thanh tiến độ,
clip thử đầu tiên). Dữ liệu nằm trong `./workspace`. Compose chỉ mở cổng trên máy này; muốn mở ra mạng LAN, sửa `ports`
và giữ `VICECUT_PASSWORD`. Chế độ trình duyệt trong Docker cần `headless = true`; chạy `tiktok-login` trên máy có màn hình
trước rồi chép `data/browser-profiles/<tài khoản>` vào `workspace/data/browser-profiles/`.

## Cấu hình quan trọng (`config.toml`)

| Mục | Ý nghĩa |
|---|---|
| `[discovery]` | từ khoá tìm live, lượt xem tối thiểu, chỉ giữ stream tiếng Việt, chặn kênh |
| `[spike]` | độ nhạy phát hiện chat bùng nổ; `pre_roll_s`/`post_roll_s` = độ dài clip |
| `[scoring] min_chat_score` | lọc sớm trước khi tốn công render |
| `[judge] min_viral_score` | chỉ đăng clip AI chấm ≥ điểm này |
| `[render] layout` | `auto` hoặc ép một layout |
| `[publish]` | chế độ đăng, tài khoản, số bài/ngày, giãn cách, mẫu caption, hashtag |
| `hold_auto_discovered` | clip từ kênh AI tự tìm phải được `approve` trước khi đăng |

## Phát triển

Xem [CONTRIBUTING.md](CONTRIBUTING.md) (quy tắc, lệnh phải xanh trước khi mở PR) và
[docs/development.md](docs/development.md). Kiến trúc: [docs/architecture.md](docs/architecture.md).

## Giới hạn đã biết

- Phần dùng YouTube/TikTok thật (yt-dlp, chat-downloader, Playwright, TikTok API) được kiểm thử bằng dữ liệu giả lập trong CI. Việc quét video đã kết thúc đã chạy thử bằng tay trên video GTA 6 thật; đăng TikTok thì chưa.
- Một số video (giới hạn tuổi, hoặc YouTube đòi xác minh) chỉ quét được khi bạn tự thêm cookie của mình.
- Link HLS của YouTube hết hạn sau vài giờ. Với buổi live rất dài, bộ ghi có thể dừng và cần chờ lượt quét tiếp theo.
- Facebook Gaming, TikTok Live và Twitch chưa hỗ trợ. Thêm nền tảng mới bằng cách viết adapter cho các port `LiveFinder`, `LiveChatSource` và `Recorder`.

## Mục đích và bản quyền

Repo này phát hành mã nguồn để học và để cộng đồng cùng đọc, sửa, hiểu một pipeline AI chạy trên máy mình. Người maintainer viết phần mềm, không vận hành app trên video của người khác và không đăng clip.

Giấy phép MIT chỉ áp dụng cho mã nguồn. Nó không cho phép cắt hay đăng lại livestream, hình game, hay nhạc của người khác. Ghi dòng nguồn trên clip không phải sự cho phép. Việc mở mã để học không làm cho việc dùng video của người khác trở thành hợp pháp. Ai chạy chương trình thì người đó tự chịu trách nhiệm về bản quyền và điều khoản của YouTube, TikTok. Văn bản đầy đủ, bằng tiếng Anh, nằm ở [DISCLAIMER.md](DISCLAIMER.md).

## Giấy phép

Mã nguồn trong repo này là [MIT](LICENSE). Grand Theft Auto, YouTube và TikTok là thương hiệu của chủ sở hữu. Chi tiết và giấy phép thư viện bên thứ ba nằm ở [NOTICE.md](NOTICE.md).
