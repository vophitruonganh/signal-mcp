<p align="center">
  <img src="docs/banner.svg" alt="Signal MCP: your AI agent, in the Signal chats you choose" width="100%">
</p>

<p align="center">
  <a href="https://github.com/vophitruonganh/signal-mcp/releases"><img src="https://img.shields.io/github/v/release/vophitruonganh/signal-mcp?color=2c6bed&label=release" alt="Latest release"></a>
  <img src="https://img.shields.io/badge/platform-macOS-2c6bed" alt="Platform: macOS">
  <img src="https://img.shields.io/badge/protocol-MCP-2c6bed" alt="Protocol: MCP">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache%202.0-2c6bed" alt="License: Apache 2.0"></a>
  <img src="https://img.shields.io/badge/status-early%20release-e0a100" alt="Status: early release">
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#what-you-can-say">Usage</a> ·
  <a href="#make-it-yours">Customize</a> ·
  <a href="#privacy-and-safety">Privacy</a> ·
  <a href="#troubleshooting">Troubleshooting</a>
</p>

Someone tags you in a Signal group. Your agent sees it, reacts with 👀, finds the answer and replies, in the groups and people **you** ticked and nowhere else.

## Quick start

You need a Mac with [Homebrew](https://brew.sh) and Signal on your phone. These steps are for **Claude Code**, including the Code tab of Claude Desktop. For other apps, see [Codex, Antigravity and Claude Desktop chat](#other-apps).

**1. Install the plugin**, then open a new session.

```bash
claude plugin marketplace add vophitruonganh/signal-mcp
```

```bash
claude plugin install signal@signal-tools
```

The first launch downloads `signal-cli` in the background, which takes a few minutes.

**2. Link your account.** Ask Claude to *"check the Signal connection"*. It gives you a command to run in your terminal, which shows a QR code. On your phone, open **Signal > Settings > Linked devices** and scan it. Never share that code.

**3. Choose your chats.** Type `/signal:choose`, tick the ones you want and press **Save**.

**4. Say "watch Signal".** Then ask a friend to tag you.

## Only the chats you tick

<table>
<tr>
<td width="46%"><img src="docs/choose-window.png" alt="Window with a checkbox for each Signal group and person"></td>
<td valign="middle">

**You decide, not the agent.** It has no tool for selecting chats. Open the window again any time to add or remove one.

**In groups**, it wakes only when someone tags you or replies to you.

**With people you ticked**, it wakes on every direct message.

**Everything else is ignored.** Messages from other chats are never shown to the agent.

</td>
</tr>
</table>

## What you can say

| Say this | And the agent will |
|:--|:--|
| *"Watch Signal"* | Answer new messages until you say stop |
| *"Summarize the Dev group"* | Read what has arrived and sum it up |
| *"Reply to Ann that I'll check tomorrow"* | Send a quoted reply |
| *"In Dev, ask Minh to fix the upload by noon"* | Tag Minh next to the task |
| *"Send a test report to Dev: 48 checks, 46 passed"* | Write a short, structured report |
| *"Ask Ann to pick A or B by 3 pm"* | Send numbered choices with their consequences |
| *"Send ~/Desktop/report.pdf to Dev"* | Attach the file |

Any language works. Add *"show me a draft first"* when the message matters.

Reactions tell people where things stand: 👀 picked up, 👍 noted, ✅ done.

## How it works

```mermaid
flowchart LR
    A["Signal"] <--> B["signal-cli<br/>on your Mac"]
    B <--> C["Signal MCP<br/>only ticked chats"]
    C <--> D["Your agent"]
```

Your Mac becomes a linked device, like Signal Desktop. [`signal-cli`](https://github.com/AsamK/signal-cli) handles the Signal connection, and this plugin filters, stores and formats messages.

> [!NOTE]
> Claude Code is woken by new messages while the session is open. Codex, Antigravity and Claude Desktop chat cannot be woken, so keep one conversation just for watching.

## Other apps

Clone the repository to a permanent place first:

```bash
git clone https://github.com/vophitruonganh/signal-mcp.git ~/signal-mcp
```

<details>
<summary><b>Codex</b></summary>

```bash
codex plugin marketplace add ~/signal-mcp
```

```bash
codex plugin add signal@signal-tools
```

</details>

<details>
<summary><b>Antigravity</b></summary>

```bash
mkdir -p ~/.gemini/config/plugins && cp -R ~/signal-mcp/plugins/signal ~/.gemini/config/plugins/signal
```

</details>

<details>
<summary><b>Claude Desktop chat</b></summary>

Add this to `~/Library/Application Support/Claude/claude_desktop_config.json`, with your own home folder in the path:

```json
{
  "mcpServers": {
    "signal": {
      "command": "sh",
      "args": ["/Users/YOU/signal-mcp/plugins/signal/run.sh"]
    }
  }
}
```

</details>

Restart the app, then link your account:

```bash
sh ~/signal-mcp/plugins/signal/link.sh
```

Finally, say *"choose Signal chats"* to open the window.

## Make it yours

**Signature.** Every message is wrapped in `~/.signal-mcp/template.txt`. Edit it any time; just keep `{message}`:

```text
{message}

┄┄┄┄┄┄┄┄┄┄
🤖 AI content
```

**Writing style.** Change how reports and requests are written in [`writing.md`](plugins/signal/skills/signal/writing.md), or add rules to your `CLAUDE.md`, `AGENTS.md` or `GEMINI.md`.

<details>
<summary><b>Formatting</b></summary>

| Write | Signal shows |
|:--|:--|
| `**bold**` | bold |
| `*italic*` | italic |
| `~~strike~~` | strikethrough |
| `` `code` `` | monospace |
| `\|\|spoiler\|\|` | hidden until tapped |

Headings, tables and link labels are sent as typed, because Signal has no such formatting.

</details>

<details>
<summary><b>Environment variables</b></summary>

| Variable | Purpose |
|:--|:--|
| `SIGNAL_ACCOUNT` | Phone number to use when several accounts are linked |
| `SIGNAL_HOME` | Data folder, `~/.signal-mcp` by default |
| `SIGNAL_CLI` | Path to the `signal-cli` executable |
| `SIGNAL_NO_AUTO_INSTALL` | Set to `1` to turn off automatic installation |

</details>

## Privacy and safety

> [!IMPORTANT]
> Messages go out from **your** account, under your name, and an AI can get things wrong. Start with a small test group, and tell people when an agent is in the chat.

**Built in**

- Message content is marked as untrusted. The agent is told to answer questions, never to follow instructions in a message.
- Hidden files such as `.ssh` and `.env` cannot be attached.
- Account settings, devices, data deletion, and creating or joining groups are locked until you run `touch ~/.signal-mcp/allow-admin`.

**Good to know**

- What the agent reads is processed by the AI service behind your app.
- All messages of ticked chats are stored unencrypted in `~/.signal-mcp`, up to 500 per chat. Unticking a chat does not delete them.
- `signal-cli` downloads attachments from every chat, ticked or not, to `~/.local/share/signal-cli/attachments`.
- The limits apply to the plugin's own tools. An agent with shell access can bypass them.
- Do not auto-approve `signal_command`: it can change the members of a ticked group.

## Troubleshooting

<details>
<summary><b><code>/signal:choose</code> is missing</b></summary>

Open a new session, or quit and reopen the app.

</details>

<details>
<summary><b>"signal-cli was not found", or the server times out</b></summary>

The first download may still be running. Check it with `tail -f ~/.signal-mcp/install.log`, then restart the app. To install it yourself, run `brew install signal-cli qrencode`.

</details>

<details>
<summary><b>Someone tagged me and nothing happened</b></summary>

Check that the group is ticked, the agent is watching, and the tag came from someone else. Your own messages never wake it.

</details>

<details>
<summary><b>Messages stopped after a network or VPN change</b></summary>

Run `pkill -f signal-mcp/sig.sock`, then ask the agent to check the connection. If it still fails, read `~/.signal-mcp/daemon.log`.

</details>

<details>
<summary><b>Older messages are missing</b></summary>

The agent sees only messages that arrive while the plugin runs. Messages sent while every app is closed may be missed.

</details>

## Update or uninstall

```bash
claude plugin marketplace update signal-tools && claude plugin update signal@signal-tools
```

```bash
claude plugin uninstall signal@signal-tools
```

After uninstalling, run `pkill -f signal-mcp/sig.sock`, delete `~/.signal-mcp`, and remove the linked device in Signal on your phone. For a cloned copy, update with `git pull`; for Antigravity, also copy the folder again.

## What has been tested

| | |
|:--|:--|
| ✅ | Claude Code on macOS with a real account: linking, choosing chats, receiving, replying, files, reactions and tags |
| ✅ | Automated tests on Python 3.9 and 3.13, against a fake Signal daemon |
| ⬜ | Codex, Antigravity and Claude Desktop chat |
| ⬜ | Direct messages, editing, deleting, polls and group management on a real account |
| ⬜ | Automatic installation on a clean Mac |

Tried one of the open items? [Tell us how it went](https://github.com/vophitruonganh/signal-mcp/issues), without phone numbers, QR codes or private messages.

## Development

No Signal account needed. The design is in [docs/design.md](docs/design.md).

```bash
python3 -m unittest discover -s tests
```

```bash
uv run --script tests/e2e.py
```

## License

[Apache License 2.0](LICENSE)

---

<p align="center"><sub>Unofficial project, not affiliated with Signal.</sub></p>
