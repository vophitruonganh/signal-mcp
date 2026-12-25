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

You need a Mac and Signal on your phone. Nothing else to install first.

**Let your AI install it.** Paste this into Claude Code, the Code tab of Claude Desktop, Codex or Antigravity:

```text
Install Signal MCP for me by following https://github.com/vophitruonganh/signal-mcp/blob/main/INSTALL.md
```

**Or install it yourself.** Open Terminal, paste this line and press Return:

```bash
curl -fsSL https://raw.githubusercontent.com/vophitruonganh/signal-mcp/main/install.sh | sh
```

Then, in the window that opens:

1. Scan the QR code with your phone (**Signal > Settings > Linked devices**).
2. Tick the chats you want and press **Save**.

Quit and reopen your app, say **"watch Signal"**, and ask a friend to tag you.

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
<summary><b>The window did not open, or I closed it</b></summary>

Run the install line again, or ask your agent to "set up Signal". Details are in `~/.signal-mcp/setup.log` and `~/.signal-mcp/install.log`.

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

To update, run the install line again. Your chats, template and linked account are kept.

To uninstall, remove **signal** from your app's plugin or MCP settings, run `pkill -f signal-mcp/sig.sock`, delete `~/.signal-mcp`, and remove the linked device in Signal on your phone.

## What has been tested

| | |
|:--|:--|
| ✅ | Claude Code on macOS with a real account: linking, choosing chats, receiving, replying, files, reactions and tags |
| ✅ | Automated tests on Python 3.9 and 3.13, against a fake Signal daemon |
| ⬜ | Codex, Antigravity and Claude Desktop chat |
| ⬜ | Direct messages, editing, deleting, polls and group management on a real account |
| ⬜ | Installation and QR linking on a clean Mac |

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
