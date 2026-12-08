<p align="center">
  <img src="docs/brand/logo-readme.png" alt="Logo ViceCut: cây dừa và nón lá trước hoàng hôn Vice City" width="280">
</p>

<h1 align="center">ViceCut</h1>

<p align="center">
  <strong>AI tìm khoảnh khắc GTA VI, cắt thành clip dọc 9:16, kèm phụ đề tiếng Việt.</strong><br>
  Tự host, mã nguồn mở, không telemetry. Bạn xem và duyệt từng clip trong Studio trước khi đăng.
</p>

<p align="center">
  <a href="https://github.com/khangbuiquoc203/vicecut/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/khangbuiquoc203/vicecut/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://scorecard.dev/viewer/?uri=github.com/khangbuiquoc203/vicecut"><img alt="OpenSSF Scorecard" src="https://api.scorecard.dev/projects/github.com/khangbuiquoc203/vicecut/badge"></a>
  <a href="https://pypi.org/project/vicecut/"><img alt="PyPI" src="https://img.shields.io/pypi/v/vicecut.svg?logo=pypi&logoColor=white"></a>
  <a href="https://github.com/khangbuiquoc203/vicecut/releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/khangbuiquoc203/vicecut.svg"></a>
  <a href="LICENSE"><img alt="Giấy phép MIT" src="https://img.shields.io/badge/license-MIT-blue.svg"></a>
  <img alt="Python 3.12 | 3.13" src="https://img.shields.io/badge/python-3.12%20%7C%203.13-3776AB.svg?logo=python&logoColor=white">
  <img alt="Windows, macOS, Linux" src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-555.svg">
</p>

<p align="center">
  <a href="#xem-demo">Xem demo</a> ·
  <a href="#cài-đặt-máy-local">Cài đặt</a> ·
  <a href="docs/getting-started.md">Hướng dẫn (tiếng Anh)</a> ·
  <a href="README.md">English</a> ·
  <a href="README.zh.md">中文</a>
</p>

---

ViceCut theo dõi cộng đồng GTA 6 (GTA VI) Việt Nam thay bạn. Với những kênh bạn theo dõi, nó tìm khoảnh khắc đáng chia sẻ trong live đã kết thúc và video đã đăng, cắt thành clip dọc có phụ đề tiếng Việt hiện từng chữ và hook viết theo giọng meme, rồi xếp hàng đăng TikTok sau khi bạn duyệt. Mọi thứ chạy trên máy của bạn, bằng model AI local. Cái tên ViceCut lấy từ Vice City.

## Xem demo

<p align="center">
  <img src="docs/images/review.gif" alt="Duyệt một clip trong ViceCut Studio: xem đúng bài sẽ đăng, sửa caption, duyệt, rồi sang clip tiếp theo" width="800">
</p>
<p align="center"><em>Duyệt clip: xem đúng bài sẽ đăng, sửa, duyệt, rồi chuyển sang clip kế tiếp.</em></p>

<p align="center">
  <img src="docs/images/scan.gif" alt="Quét một video YouTube và theo dõi từng bước trên trang Jobs" width="800">
</p>
<p align="center"><em>Dán link YouTube, rồi theo dõi từng bước quét, từ tín hiệu đầu tiên đến clip đã render.</em></p>

<p align="center">
  <img src="docs/images/keyboard.gif" alt="Dùng ViceCut Studio bằng bàn phím: bảng lệnh, bảng clip, tua bằng J K L, N sang clip tiếp, A để duyệt, và danh sách phím tắt" width="800">
</p>
<p align="center"><em>Làm việc bằng bàn phím: Ctrl/Cmd+K để nhảy tới chỗ cần đến, J/K/L để tua, N sang clip tiếp, A để duyệt, ? để xem toàn bộ phím tắt.</em></p>

> Ảnh và video trong trang này đều lấy từ chế độ demo có sẵn (`vicecut serve --demo`): streamer và clip là dữ liệu giả, video demo do ffmpeg vẽ (không dùng hình game), không gọi dịch vụ bên ngoài. Giao diện web bằng tiếng Anh. Phần khán giả nhìn thấy, gồm hook, phụ đề, caption và hashtag, bằng tiếng Việt.

## Tính năng

- 🔎 **Video GTA 6 của người Việt.** Live đã kết thúc và video của kênh bạn theo dõi. Nếu muốn, trang **Discover** còn tìm thêm video GTA 6 / GTA VI tiếng Việt trong tuần. Video không phải tiếng Việt, hoặc không nói về GTA 6, sẽ bị bỏ qua. Mỗi video chỉ quét một lần. Video YouTube đòi đăng nhập thì được để riêng, không quét lại.
- ⚡ **Tìm khoảnh khắc từ nhiều tín hiệu.** Chat replay (đoạn chat tăng đột biến so với mức nền, kèm từ "hype" như `vãi`, `=))`), mốc thời gian trong bình luận, đường "Most replayed" của YouTube, độ to của âm thanh. Khi video không có chat, AI **đọc lời streamer** để tìm phản ứng, pha fail và câu nói hài. Chỉ những đoạn được chọn mới được tải về. Không bao giờ tải cả video.
- 🧠 **AI chọn, cắt và viết.** Whisper chép lời. LLM local (Ollama) cắt đúng khoảnh khắc, chấm điểm từ 0 đến 10, rồi viết hook, caption và hashtag theo giọng meme Việt. Model nhìn hình kiểm tra clip có đúng là GTA hay không. Mặc định khoảng 5 clip, mỗi clip 30–45 giây, cho mỗi giờ video.
- 📱 **Render 9:16.** Nếu video có webcam thì khung webcam nằm trên, gameplay ở dưới hoặc nền mờ. Phụ đề hiện từng chữ, có hook và dòng ghi nguồn streamer, âm lượng được chuẩn hoá về −14 LUFS. Máy có GPU hỗ trợ thì dùng NVENC.
- ✅ **Bạn duyệt trước khi đăng.** Mọi clip đều chờ bạn xem. Có phím tắt, hoàn tác, và nút sang clip tiếp theo. Bạn thấy đúng bài sẽ đăng trước khi bấm duyệt, có thể tạm dừng đăng bất cứ lúc nào, và đăng lỗi thì thử lại được.
- 🖥️ **Studio dùng được bằng bàn phím.** Giao diện sáng và tối. Bảng lệnh Ctrl/Cmd+K để nhảy tới trang bất kỳ, hoặc dán link YouTube là quét ngay. Khi duyệt: A để duyệt, R để loại, J/K/L để tua, N để sang clip tiếp. Thư viện clip xem theo dạng ảnh hoặc dạng bảng.
- 💾 **Ổ đĩa không bị đầy dần.** Có giới hạn dung lượng cho thư mục dữ liệu, mặc định 50 GB. File của clip đã xong, cũ nhất, bị xoá trước. Clip đang chờ bạn duyệt thì không đụng tới.
- 🎥 **Ghi livestream, mặc định tắt.** Vẫn có thể ghi live vào ring buffer và cắt theo chat ngay khi đang phát (`live.enabled`).
- 📤 **Đăng TikTok, đang thử nghiệm.** Ba chế độ: trình duyệt (Playwright, bạn tự đăng nhập), API chính thức, hoặc dry-run. Dry-run là mặc định, chỉ ghi file, không đăng thật.
- **`scan-vod`.** Cắt clip từ một video hoặc một buổi live đã kết thúc.

## Ảnh màn hình

| | |
|---|---|
| ![Dashboard: việc cần làm, clip mới nhất, tác vụ đang chạy](docs/images/dashboard.png) | ![Duyệt clip: video, lý do AI chọn, và đúng bài sẽ đăng](docs/images/clip-review.png) |
| ![Thư viện clip dạng ảnh, chia theo trạng thái](docs/images/clips.png) | ![Thư viện clip dạng bảng: hook, kênh, điểm, độ dài, ngày](docs/images/clips-table.png) |
| ![Bảng lệnh: nhảy tới một trang, hoặc quét link YouTube vừa dán](docs/images/palette.png) | ![Toàn bộ phím tắt, mở bằng phím ?](docs/images/shortcuts.png) |
| ![Discover: video GTA VI trong tuần, xếp theo tốc độ được xem](docs/images/discover.png) | ![Một lượt quét trên trang Jobs](docs/images/jobs.png) |
| ![Publishing: hàng đợi, thử lại và tạm dừng](docs/images/publishing.png) | ![Settings, mục Storage: dung lượng đang dùng so với giới hạn](docs/images/storage.png) |
| ![Giao diện sáng: Dashboard](docs/images/dashboard-light.png) | ![Giao diện sáng: duyệt clip](docs/images/clip-review-light.png) |
| ![Trên điện thoại: Dashboard với menu More, và trang duyệt clip](docs/images/phone.png) | ![Trình cài đặt kiểm tra máy và gợi ý cách sửa](docs/images/wizard-system.png) |

## Cài đặt (máy local)

Cần Python từ 3.12 trở lên, ffmpeg, và font có dấu tiếng Việt (Noto Sans). Nên cài thêm Ollama.

```bash
git clone https://github.com/khangbuiquoc203/vicecut.git && cd vicecut
python -m venv .venv && source .venv/bin/activate
pip install -e "./python[dev]"
playwright install chromium          # chỉ cần khi đăng bằng trình duyệt
ollama pull qwen2.5:7b-instruct      # LLM local: chấm điểm và viết caption tiếng Việt

vicecut init                        # tạo config.toml, thư mục data/ và database
```

Mở `config.toml`, sửa `[[watchlist]]` thành các kênh bạn muốn theo dõi, và điền tài khoản trong `[publish] accounts`.

### Windows, máy có GPU NVIDIA

```powershell
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -e ".[dev,gpu]"   # gpu = cuBLAS/cuDNN cho Whisper
winget install --id DenoLand.Deno -e --source winget                # yt-dlp cần deno để tải video YouTube
winget install --id Ollama.Ollama -e --source winget
. .\python\scripts\env.ps1      # mỗi terminal mới: bật venv, thêm deno/CUDA vào PATH, ép UTF-8
```

Trong `config.toml`, mục `[transcribe]`: đặt `device = "cuda"`, `compute_type = "float16"`, và `model = "kiendt/PhoWhisper-large-ct2"`. Đây là PhoWhisper của VinAI. Khi so với `large-v3-turbo` và EraX-WoW-Turbo, nó chép tiếng Việt chính xác nhất. `vocabulary` là danh sách tên riêng và tiếng lóng, để Whisper viết đúng những từ đó.

### Cấu hình chất lượng cao (chậm hơn, cần GPU 16 GB)

```powershell
uv pip install --python .venv\Scripts\python.exe torch torchaudio --index-url https://download.pytorch.org/whl/cu128
uv pip install --python .venv\Scripts\python.exe -e ".[dev,gpu,quality]"
ollama pull qwen2.5:14b-instruct
ollama pull gemma3:12b
```

```toml
[transcribe]
secondary_models = ["large-v3-turbo"]   # bản chép thứ hai, trên âm thanh gốc, để AI đối chiếu
vocal_isolation = "alternative"         # thêm một bản chép trên giọng đã tách (Demucs)
[judge]
model = "gemma3:12b"                    # tiêu đề và caption hấp dẫn nhất khi A/B
[subtitles]
model = "qwen2.5:14b-instruct"          # sửa lỗi và chia dòng phụ đề tốt nhất khi A/B
[render]
font = "Be Vietnam Pro ExtraBold"
fonts_dir = "assets/fonts"
```

Mỗi clip đi qua các bước sau:

1. PhoWhisper chép âm thanh gốc để lấy mốc thời gian.
2. Thêm hai bản đối chiếu: PhoWhisper trên giọng đã tách, và bản turbo.
3. AI biên tập: sửa lỗi bằng cách so ba bản, chia dòng theo nghĩa, và che từ thô tục.
4. Bộ lọc từ thô tục cố định chạy thêm một lượt.
5. AI viết 5 phương án tiêu đề. Bộ lọc bỏ phương án quá dài, quá chung, hoặc chép lại ví dụ trong prompt.
6. AI chọn một phương án và tô màu từ khoá.
7. Render. Tiêu đề pop-in được đặt theo layout, để không che mặt streamer.

## Thử trong 5 phút, chưa đăng gì

```bash
vicecut discover                                   # xem livestream Việt đang phát
vicecut scan-vod "https://www.youtube.com/watch?v=<id buổi live cũ>" --max-clips 3 --no-publish
ls data/clips/                                      # clip 9:16 đã render
```

## Chạy tự động

```bash
vicecut run          # tìm live, ghi và đọc chat, cắt, chấm điểm, render, xếp hàng, rồi đăng
vicecut queue        # xem hàng đợi: HELD là chờ duyệt, QUEUED là chờ tới lượt, FAILED là lỗi
vicecut approve <id> # duyệt clip từ kênh AI tự tìm thấy
vicecut status       # thống kê
```

Mặc định `publish.mode = "dry_run"`. Clip và caption được ghi vào `data/dry-run/<tài khoản>/`, không đăng đi đâu cả. Nên chạy thử vài ngày, xem output ổn, rồi mới bật đăng thật.

## Đăng lên TikTok

### Cách 1: trình duyệt (`mode = "browser"`), đăng công khai được ngay

```bash
vicecut tiktok-login main     # mở Chrome, bạn tự đăng nhập TikTok, xong thì nhấn Enter
```

Phiên đăng nhập nằm trong `data/browser-profiles/main/`. Mỗi tài khoản trong `accounts` cần đăng nhập một lần. Nếu TikTok đổi giao diện, sửa selector trong `[tiktok_browser] selectors`. Không cần sửa code.

⚠️ Tự động hoá trình duyệt có thể vi phạm điều khoản của TikTok, và tài khoản có thể bị hạn chế hoặc khoá. ViceCut không giả lập vân tay trình duyệt, cũng không vượt captcha. Nên giữ nhịp thấp. Mặc định là 6 bài một ngày, mỗi bài cách nhau 90 phút.

### Cách 2: API chính thức (`mode = "official"`)

1. Tạo app trên developers.tiktok.com. Bật **Login Kit** và **Content Posting API (Direct Post)**. Thêm redirect URI `http://localhost:8765/callback`.
2. Ghi `TIKTOK_CLIENT_KEY` và `TIKTOK_CLIENT_SECRET` vào `.env`.
3. Chạy `vicecut tiktok-auth main`, rồi cấp quyền trên trình duyệt.

App chưa qua audit của TikTok chỉ đăng được ở chế độ riêng tư (`SELF_ONLY`). ViceCut tự hạ mức riêng tư xuống đúng mức TikTok cho phép. Sau khi app qua audit, bài sẽ đăng công khai. `post_mode = "inbox"` gửi bản nháp vào app TikTok, để bạn tự bấm Đăng.

## ViceCut Studio (giao diện web)

Giao diện web bằng tiếng Anh. Nội dung clip, gồm hook, phụ đề, caption và hashtag, vẫn là tiếng Việt.

```bash
pipx install vicecut           # cài từ PyPI, giao diện đi kèm, không cần Node.js hay clone repo
vicecut serve                  # dữ liệu thật, mở http://127.0.0.1:8080
vicecut serve --demo           # dữ liệu giả, không gọi YouTube, Ollama hay TikTok
```

Các màn hình gồm Dashboard, Live, Clips (duyệt và sửa caption), Publishing, Streamers, Discover (gợi ý kênh), tài khoản TikTok, Jobs, và Settings. Toàn bộ cấu hình nằm trong Settings, lưu trong database, và có hiệu lực ngay cả khi engine đang chạy. Bật hoặc tắt engine ở thanh trên cùng.

**Đặt mật khẩu nếu mở ra ngoài máy mình.** Mặc định Studio chỉ mở trên `127.0.0.1`. Muốn cho máy khác truy cập, hoặc chạy bằng Docker, phải đặt mật khẩu trước. Không có mật khẩu thì server từ chối khởi động.

```bash
vicecut set-password           # hoặc đặt VICECUT_PASSWORD, hoặc vào Settings > System
vicecut serve --host 0.0.0.0
```

Muốn phát triển giao diện từ mã nguồn, xem [CONTRIBUTING.md](CONTRIBUTING.md).

## Hook (dòng chữ 2–4 giây đầu clip)

Hook là câu hài nhất của chính clip đó. Có hai kiểu: trích nguyên văn lời streamer ngay trước lúc chat bùng lên, hoặc một câu tự viết. AI tạo 6 phương án, 3 câu trích và 3 câu tự viết. `HookPolicy` loại những câu không đạt: quá dài, có link, có `@` hoặc `#`, quá nhiều emoji, hoặc câu trích không có trong transcript. Sau đó AI chấm độ hài và chọn một câu. Không có AI thì hook lấy câu thoại ngay trước lúc chat tăng đột biến.

Cấu hình nằm ở `[hook]`. Prompt nằm trong `python/src/vicecut/adapters/llm/prompts/`, và đổi được qua `hook.prompt_dir`, không cần sửa code.

```bash
vicecut hooks-eval --clips 5     # chạy trên python/tests/fixtures/hooks và 5 clip gần nhất, ra out/hook_eval.html
vicecut rehook <clip_id>         # viết lại hook và render lại một clip chưa đăng
vicecut rehook --all-pending     # làm vậy với mọi clip chưa đăng
```

## Docker (chạy 24/7 trên máy mình)

```bash
git clone https://github.com/khangbuiquoc203/vicecut.git && cd vicecut
cp .env.example .env            # mở .env và đặt VICECUT_PASSWORD, dùng mật khẩu dài
docker compose up -d            # Studio: http://127.0.0.1:8080
```

Mở Studio, đăng nhập bằng mật khẩu vừa đặt, rồi làm theo trình hướng dẫn. Trình này kiểm tra máy, tải model AI có thanh tiến độ, và kết thúc bằng một clip thử. Dữ liệu nằm trong `./workspace`. File compose chỉ mở cổng trên máy này. Muốn mở ra mạng LAN thì sửa `ports`, và vẫn giữ `VICECUT_PASSWORD`.

Chế độ trình duyệt trong Docker cần `headless = true`. Hãy chạy `tiktok-login` trên máy có màn hình trước, rồi chép `data/browser-profiles/<tài khoản>` vào `workspace/data/browser-profiles/`.

Đã có image dựng sẵn cho amd64 và arm64: `docker pull ghcr.io/khangbuiquoc203/vicecut:0.1` (hoặc `:latest`). Muốn dùng image đó thay vì tự build, trong `docker-compose.yml` đặt `image: ghcr.io/khangbuiquoc203/vicecut:0.1` cho service `vicecut`, rồi bỏ dòng `build`.

## Cấu hình quan trọng (`config.toml`)

| Mục | Ý nghĩa |
|---|---|
| `[discovery]` | Từ khoá tìm live, lượt xem tối thiểu, chỉ giữ stream tiếng Việt, danh sách kênh bị chặn |
| `[spike]` | Độ nhạy khi phát hiện chat tăng đột biến. `pre_roll_s` và `post_roll_s` quyết định độ dài clip |
| `[scoring] min_chat_score` | Lọc sớm, trước khi tốn công render |
| `[judge] min_viral_score` | Chỉ đăng clip mà AI chấm từ mức này trở lên |
| `[render] layout` | `auto`, hoặc ép một layout cố định |
| `[publish]` | Chế độ đăng, tài khoản, số bài mỗi ngày, khoảng cách giữa các bài, mẫu caption, hashtag |
| `hold_auto_discovered` | Clip từ kênh do AI tự tìm phải được `approve` trước khi đăng |

## Phát triển

Xem [CONTRIBUTING.md](CONTRIBUTING.md) để biết quy tắc và những lệnh phải xanh trước khi mở PR, cùng [docs/development.md](docs/development.md). Kiến trúc nằm ở [docs/architecture.md](docs/architecture.md).

## Giới hạn đã biết

- Phần nói chuyện với YouTube và TikTok thật (yt-dlp, chat-downloader, Playwright, TikTok API) được kiểm thử bằng dữ liệu giả trong CI. Quét video đã kết thúc thì đã chạy thử tay trên video GTA 6 thật. Đăng TikTok thì chưa.
- Một số video bị giới hạn tuổi, hoặc YouTube đòi xác minh, chỉ quét được khi bạn tự thêm cookie của chính mình.
- Link HLS của YouTube hết hạn sau vài giờ. Với buổi live rất dài, bộ ghi có thể dừng giữa chừng và phải đợi lượt quét sau.
- Facebook Gaming, TikTok Live và Twitch chưa được hỗ trợ. Muốn thêm nền tảng mới thì viết adapter cho các port `LiveFinder`, `LiveChatSource` và `Recorder`.

## Mục đích và bản quyền

Repo này công bố mã nguồn để học, và để mọi người cùng đọc, sửa, hiểu một pipeline AI chạy trên máy của chính mình. Người bảo trì viết phần mềm. Người bảo trì không chạy ViceCut trên video của người khác, và không đăng clip.

Giấy phép MIT chỉ áp dụng cho mã nguồn. Nó không cho phép cắt hay đăng lại livestream, hình game, hay nhạc của người khác. Ghi dòng nguồn trên clip không có nghĩa là đã được phép dùng. Việc mở mã để học cũng không biến việc dùng video của người khác thành việc hợp pháp. Ai chạy chương trình thì người đó tự chịu trách nhiệm về bản quyền, và về điều khoản của YouTube cùng TikTok. Bản đầy đủ, bằng tiếng Anh, nằm ở [DISCLAIMER.md](DISCLAIMER.md).

## Giấy phép

Mã nguồn trong repo này dùng giấy phép [MIT](LICENSE). Grand Theft Auto, YouTube và TikTok là thương hiệu của chủ sở hữu. Chi tiết và giấy phép của thư viện bên thứ ba nằm ở [NOTICE.md](NOTICE.md).
