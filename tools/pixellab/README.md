# PixelLab art pipeline

Build-time helper for generating pixel-art sprites from text via the
[PixelLab](https://www.pixellab.ai) API, for use as game assets.

`pixellab.py` is a zero-dependency Python 3 script (stdlib + `curl`). It reads
the account **Secret** from the `PIXELLAB_SECRET` environment variable and never
stores it on disk.

## ⚠️ One-time setup: allow the API through the cloud egress proxy

Claude Code cloud sessions default to **Trusted** network access, which blocks
`api.pixellab.ai`. You must allow it once:

1. Go to **claude.ai/code**. In the row above the message box, click the **cloud
   icon** showing the current environment name (e.g. *Default*).
2. Hover the environment and click the **settings gear**.
3. Set **Network access** to **Custom**, then add this line under *Allowed
   domains* (leave *"include default list of common package managers"* checked):
   ```
   api.pixellab.ai
   ```
   *(Or just set Network access to **Full** if you prefer.)*
4. Save.
5. **Start a new cloud session** on this repo/branch. The network change only
   takes effect at session start — an already-running session stays blocked.

Verify from within a new session:
```bash
git checkout claude/game-project-setup-7n8653   # if not already on it
PIXELLAB_SECRET=<your-secret> python3 tools/pixellab/pixellab.py balance
```
A `HTTP 200 / OK auth works` means the pipe is open.

## Providing the secret

The PixelLab **Secret** is on your account page (the `Secret` field). Two ways:

- **Convenient (personal environment):** add `PIXELLAB_SECRET=<secret>` to the
  environment's *Environment variables* box in the same settings dialog. It then
  exists in every new session automatically. Caveat: that box is readable by
  anyone who can use the environment, so only do this on a personal environment,
  and rotate the secret (refresh icon on the account page) if it ever leaks.
- **Careful:** don't store it anywhere — paste it to Claude in chat when needed
  and it'll be exported for that session only (`export PIXELLAB_SECRET=...`).

Never commit the secret. `.gitignore` already excludes `.env*` / `*.secret`.

## Usage

```bash
# free — verifies auth, spends nothing
python3 tools/pixellab/pixellab.py balance

# generate a sprite (costs one generation from the monthly quota)
python3 tools/pixellab/pixellab.py gen "cute red dragon" \
    --size 64x64 --no-background -o tools/pixellab/out/dragon.png
```

`gen` options: `--size WxH` (default `64x64`), `--no-background` (transparent),
`--negative "..."`, `--seed N` (reproducible). Output PNGs land in
`tools/pixellab/out/` by default, which is git-ignored — move keepers into the
game's asset folder deliberately.

## Endpoints wrapped

| Method | Path                     | Cost | Notes                         |
| ------ | ------------------------ | ---- | ----------------------------- |
| GET    | `/balance`               | free | auth + connectivity check     |
| POST   | `/generate-image-pixflux`| 1 gen| text → pixel art (this tool)   |

The full API also offers `generate-image-bitforge` (style-reference), `rotate`,
`inpaint`, `animate-with-skeleton`, and `animate-with-text` — easy to add as new
subcommands once the basic pipe is confirmed working.
