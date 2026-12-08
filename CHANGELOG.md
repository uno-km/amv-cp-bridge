# Changelog

## Unreleased

### Fixed (2026-12-03, still-working reply)
- A reply "아직 작업하는 중입니다" without an image is waited on for up to 120 s before the job is failed. Whether the image then arrives in the same reply has not been confirmed live.

### Fixed (2026-12-03, progress placeholder)
- An image job is no longer ended while the reply only says "이미지 생성 중..." (the bridge reported "no image" and failed over although the image was still being made).

### Fixed (2026-12-03, leftover attachments)
- Files left in the composer by an interrupted job are removed before the next prompt; they were kept, piled up and blocked sending (or would have been sent as extra references).
- A prompt is not sent until the upload progress bar is gone; after 60 s the job fails with `AMU_ERR_ATTACHMENT`.

### Fixed (2026-12-03, daily limit wording)
- "오늘은 이미지를 더 생성할 수 없습니다" is recognised as the daily image limit (6 h cooldown, failover) instead of a policy refusal.
- "지금은 이미지를 더 생성할 수 없습니다. 내일 다시 …" is recognised the same way (it was classified as a transient limit, without cooldown).

### Fixed (2026-12-02, claimed image limit)
- A reply that claims an "image generation limit" without naming a daily quota is no longer treated as a policy refusal (HTTP 422, no failover): the next account is tried, without starting the 6 h cooldown. If it is the last account the gateway answers 429.

### Fixed (2026-11-30, image generation)
- A prompt is no longer sent when a reference file is missing or cannot be attached (`AMU_ERR_ATTACHMENT`).
- An account that reports the daily image limit is skipped for image requests for 6 h (`AMV_CP_IMAGE_QUOTA_COOLDOWN_SEC`); when every account is waiting the error names them.
- Watchdog: an image job is aborted after `timeout_sec + 150 s` instead of waiting forever when the browser disappears (`AMU_ERR_WATCHDOG`).

### Security
- Browser-origin guard: requests whose `Origin` is not an allow-listed dashboard origin or a `chrome-extension://` origin, cross-site browser requests and non-loopback `Host` headers are rejected (403).
- Attachments from browser-origin requests accept only data URIs; unresolvable attachments (missing file, malformed data URI) return 400 instead of being skipped, and temporary files from a partially parsed request are removed.

## 1.4.1

### Fixed
- **Session Bloat Prevention & Single-Tab Enforcement**: Added `session.restore_on_startup = 5` and `_prune_stale_session_files()` (removing accumulated `Default/Sessions/Tabs_*` and `Session_*` files while preserving M365 authentication cookies), trimmed extra tabs to a single page in `connect()`, and reused the cold-boot tab in `verify_login()`.
- **Strict FIFO Queue & Accurate Queue Metrics**: Replaced unordered polling in `CopilotPool.acquire_worker()` with a FIFO ticket queue (`_wait_tickets`, `_ticket_seq`) and separated `queued` vs `running` tracking in active request status.
- **MCP Double-Launch Collision Prevention**: Restricted direct local `engine` fallback in `mcp_server.py` strictly to `ConnectionRefusedError` and increased default gateway timeout via `COPILOT_MCP_TIMEOUT_SEC` (`360s`), preventing colliding Edge profile launches during slow or queued gateway calls.
- **Login Window Hold & Scalable Verify Timeout**: Updated `open_login()` to keep already signed-in windows open until user close or timeout (`hold_if_signed_in=True`), eliminated offline `netstat` blocking in `brief()`, and scaled GUI `_verify_all()` request timeout by account count.

### Changed
- **English-First `README.md` & Updated `FOR_AI_README.md`**: Rewrote `README.md` in clean English (maintaining single-line shell block compliance for `regression_check.py`) and updated `FOR_AI_README.md` with a step-by-step autonomous zero-to-working installation playbook, corrected `master` branch installer URLs, and current `v1.4.1` architecture invariants.

## 1.4.0

### Added
- **Dynamic GitHub Release Hot-Swap Auto-Updater (`amv_cp_bridge.updater`, `/api/update/check`, `/api/update/apply`)**: Added periodic 30-minute background release polling in both the native desktop GUI and the web dashboard (`/dashboard`). In frozen Windows EXE mode, clicking the update banner downloads `amv-cp-bridge.exe` directly from the latest GitHub Release, validates the published `.sha256` checksum, spawns a detached PowerShell atomic hot-swap helper with `.bak` rollback safety, and automatically relaunches the updated executable.
- **Hot-Mode Renderer Memory Tab Recycling (`CopilotWorker._recycle_tab`)**: Automatically opens a fresh Copilot tab before closing accumulated old tabs every 15 requests (`COPILOT_TAB_RECYCLE_INTERVAL`) or after a timeout/DOM error in `hot` standby mode, reclaiming renderer memory while preserving conversation continuity when `reset_chat=False`.
- **University & Enterprise SSO Self-Healing + KMSI Auto-Confirm**: Added automatic `"Stay signed in?"` (`#idSIButton9`) confirmation, configured email matching in `accounts.json`, and full timeout allowance during live verification and prompt submission for multi-hop SAML/ADFS SSO redirects.
- **GitHub Actions Automated Release Pipeline (`.github/workflows/release.yml`)**: Automated Windows test execution, PyInstaller EXE packaging, `selftest` verification, `.sha256` checksum generation, and browser extension zip publishing on `v*.*.*` tag pushes.

### Fixed
- **Zero-Orphan Process Tree Teardown (`_teardown_browser`)**: Tracked direct browser spawn PID (`_browser_pid`), snapshot listening PIDs prior to Playwright socket disconnect, added `--disable-background-mode` / `--disable-background-networking` / `--disable-sync` / `--no-service-autorun` launch flags, and sanitized `Default/Preferences` (`exit_type: "Normal"`) before launch to prevent orphan `msedge.exe` accumulation and session crash-restore popups.

## 1.3.0

### Added
- **Standalone Multi-Account Parallel Pool**: Released `CopilotPool` queue lock immediately after atomic worker reservation (`_reserved`), enabling true concurrent execution across multiple logged-in Copilot worker ports while deprioritizing `login_state == "required"` workers.
- **Native Image Generation Gateway Endpoint (`POST /v1/images/generations`)**: Added `CopilotWorker.generate_image` and `CopilotPool.generate_image` with in-page `data:`/`blob:`/`https:` image byte extraction, reference SHA-256/dimension filtering, structured error classification (HTTP 422 policy refusal, HTTP 429 quota/transient limit), and cross-worker buffered failover.
- **Structured Reasoning & DeepThink Stream Separation (`amv_cp_bridge.reasoning`)**: Added `ReasoningStreamParser`, DeepThink directive toggle support, and `reasoning_content` / `content` SSE delta separation.
- **Per-Account Browser Preference & Manual Window Control**: Added `"browser": "chrome" | "edge"` fallback preference alongside `Last Browser` preservation, `external` status flagging for manually opened sessions, and single-worker shutdown via `POST /api/accounts/{port}/close`.
- **Generic Telemetry Source Attribution**: Supported `X-Bridge-Source` and `X-Client-App` headers across REST endpoints cleanly without client-specific coupling.

### Changed
- Removed client-specific file lock env hooks and `/api/telemetry/record` bypass endpoint so all usage is recorded centrally by the bridge server.
- Buffered non-streaming `CopilotPool.query()` per attempt so mid-stream worker failures discard partial output before failing over to another worker.

## 1.2.1

### Added
- **Entra ID Conditional Access Fast-Fail**: Added proactive sub-1.5s detection of login gate URLs (`login.microsoftonline.com`, `login.live.com`, `login.microsoft.com`), eliminating the previous 45-second composer timeout when enterprise sessions are revoked after idle periods.
- **OpenAI Standard HTTP 401 Unauthorized**: Automatically maps `CopilotLoginRequired` to a clean `401 Unauthorized` with `{"error": {"message": "...", "type": "authentication_error", "code": "session_expired"}}` across both streaming SSE chunks and standard REST endpoints, allowing IDEs (Cursor, Cline, Continue.dev) to instantly recognize re-authentication states without hanging.
- **Native OS Desktop Tray Toast Notifications**: Automatically dispatches a system tray balloon / OS toast notification when session expiration is detected, alerting the user to re-authenticate with a single click.
- **Copilot Designer (DALL-E 3) Markdown Image Streaming**: Extracted live DOM generated image elements (`data:image/` or `blob:` or URL) and formatted them directly as Markdown images (`![alt](url)`). Eliminates streaming timeout when Copilot generates high-resolution images without intermediate inner text.
- **FastMCP Concurrency & Shared Standby Documentation**: Formally documented that FastMCP stdio connections route through the centralized gateway (`127.0.0.1:11500`), sharing the exact same authenticated browser session, warm standby countdown timer, and 0MB memory reclamation lifecycle with `/v1/chat/completions`.
- **Community Shout-Out**: Special thanks to Reddit users `u/nameupp` and `u/kantorcodes1` for highlighting enterprise Entra ID session revocation edge cases and FastMCP multiplexing behavior.

## 1.2.0

### Added
- **Multimodal Vision & File Attachment Support**: Full OpenAI-compatible multimodal input support for `/v1/chat/completions`:
  - Accepts `content` as an array of items (`{"type": "text", "text": "..."}` and `{"type": "image_url", "image_url": {"url": "data:image/...;base64,..."}}`).
  - Supports Base64 data URLs for PNG, JPEG, GIF, WEBP images and PDF documents.
  - Automatically decodes and persists payloads into secure local temporary files (`~/.amv_cp_bridge/temp_uploads/`).
  - Automates file attachment via Playwright CDP file injection (`page.set_input_files('input[type="file"]')`) directly into the active Copilot web session.
  - Automatic post-query cleanup guarantees zero disk leakage (`cleanup_temp_files`).
- **Direct Local File Path Ingestion**: Supports local file paths and `file://` URLs in `content` items (`{"type": "file_path", "path": "..."}`).

## 1.1.0

### Added
- **Operation Mode Configuration**: Added user-selectable engine lifecycle modes in native GUI, web dashboard, and persistent `~/.amv_cp_bridge/settings.json`:
  - **Cold Launch (콜드 유지 / Ephemeral 0MB)**: Forcibly terminates the Edge browser immediately after query completion to guarantee 0MB idle memory footprint (default).
  - **Hot Standby (핫로딩 / 웜 스탠바이)**: Keeps Edge browser running in background for a configurable standby window for ultra-fast consecutive responses (<5s) and session context retention.
- **Configurable Standby Timeout (초 단위)**: Customizable countdown timer (10s ~ 86400s, with quick 60s, 300s, 600s, 1800s presets) that automatically shuts down Edge and reclaims memory to 0MB when idle.
- **Dynamic Settings REST API**: Added `GET /api/settings` and `POST /api/settings` endpoints for runtime configuration persistence.
- **Dedicated Settings Tab**: Added "⚙️ 설정" (Settings) tab in both the native CustomTkinter GUI and the web dashboard (`/dashboard`) with real-time feedback, detailed descriptions, and instant engine synchronization.
- **Live Standby Countdown Display**: The account status cards in the GUI and web dashboard now display remaining seconds (`⏱️ XXs`) during warm standby.

## 1.0.2

### Fixed
- The account name appeared as `:9333` on the main window, and Korean text disappeared from the request queue. The native GUI decoded the live event stream one byte at a time, which discarded multi-byte characters.
- Words such as `복사`, `공유`, and `편집` were removed from answers wherever they appeared. Only status text before the answer and button labels on their own line are now removed.
- The Copilot status text `진행 중…` could appear at the start of an answer.
- On macOS, closing the window could leave no way to reopen it, because the tray library requires the main thread. The window now minimizes to the Dock. This change has not been run on macOS.
- The uninstaller wrote `claude_desktop_config.json` with a UTF-8 byte order mark. The file is now written without one.
- The uninstaller reported a path error when the Desktop folder could not be resolved.
- A damaged `telemetry.db` stopped the application with a raw SQLite error. The error now names the file and how to recover.

### Changed
- README commands are one line each, joined with `&&` so that a later step does not run after an earlier step fails. The Windows script list is now a table because those files are not terminal commands.
- PowerShell examples were added for the REST API because `curl` in Windows PowerShell 5.1 is an alias with different arguments.
- The release regression check fails when a README shell block has more than one line.
- The README no longer describes multi-account load balancing. Requests run one at a time, and the first free account in the list handles them. The behavior did not change in this release.

## 1.0.1

### Added
- One-line installer `scripts/setup_all.ps1` (Windows) and `scripts/setup_all.sh` (macOS). Installs Python when absent, Microsoft Edge when absent, all Python packages, and the application.
- Update check in the loading window against GitHub Releases, with a live progress log.
- Update prompt with `업데이트` and `다음에 하기` buttons. `업데이트` runs the reinstall command.
- Release notes dialog on the first launch after an install.
- Build pipeline with an isolated build environment, UPX compression, and an automated self-test. The compression result is recorded in each release.

- Browser extension package `amv-cp-bridge-extension.zip` in each release.
- One-line uninstall command that does not require the repository.

### Changed
- The uninstaller now removes the dedicated Edge profile and stops only the Edge processes that use it. It previously could stop regular Edge processes.
- Minimum Python version corrected to 3.10, which the `mcp` dependency requires.
- Application version now has a single source, `amv_cp_bridge/_version.py`.
- macOS install no longer downloads Playwright Chromium. The application uses the installed Microsoft Edge.

### Fixed
- Requests could wait with no response on a freshly opened Edge profile. Copilot displays a server-rendered input before the page is active, and the Enter key was ignored. The engine now retries until the message is confirmed as sent.
- An empty Copilot result was reported as success. The request now returns an error.
- Accounts were shown as available without any check. Accounts now show `연결됨`, `연결 확인 전`, or `로그인 필요`, with a `계정 연결` button.
- New installs no longer create a second default account on port 9334.
- The loading window appeared only after the heavy startup work. A boot screen now appears while the EXE unpacks, followed by the loading window and the main window.
- A first run no longer marks the account step as failed.
- New installs received `mcp` 2.x, which removed `mcp.server.fastmcp`. The dependency is now limited to `mcp<2`.
- macOS `.command` files were committed without the executable bit.
- `scripts/build/build_exe.py` resolved the repository root incorrectly after the scripts moved.
- The published EXE included unrelated packages from the build machine, such as `botocore`.
- The README macOS install URL pointed to a branch that does not exist.
