# Signal MCP

Let your AI agent read and answer [Signal](https://signal.org) messages, only in the groups and people you choose.

Signal MCP is a plugin for **Claude Code**, **Claude Desktop**, **Codex** and **Antigravity**. It runs a local [MCP](https://modelcontextprotocol.io) server on top of [`signal-cli`](https://github.com/AsamK/signal-cli), linked to your own Signal account.

<img src="docs/choose-window.png" alt="The window for choosing Signal chats, with a checkbox for each group and person" width="420">

> [!IMPORTANT]
> This is an early release (0.1.0) and an unofficial project, not affiliated with Signal. Messages are sent from **your** account, under your name. Try it in a small test group first. See [what has been tested](#project-status).

## Contents

- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [First-time setup](#first-time-setup)
- [Usage](#usage)
- [Customization](#customization)
- [Security and privacy](#security-and-privacy)
- [Troubleshooting](#troubleshooting)
- [Updating and uninstalling](#updating-and-uninstalling)
- [Project status](#project-status)
- [Development](#development)

## Features

- **You choose the chats.** Pick groups and people in a checkbox window. The agent has no tool to select chats for itself.
- **Live messages.** In a group, the agent is notified when someone tags or replies to you. For a chosen person, it is notified of every direct message.
- **Seen and done reactions.** Each message the agent picks up gets 👀. The agent then replies, or changes the reaction when the work is done.
- **Natural replies.** Quoted replies, files, tags by name (`@[Ann]`), and Markdown turned into Signal formatting.
- **Better reports.** A built-in writing guide covers test reports, status updates, incidents, reviews and requests for a decision.
- **Your template.** Change or remove the signature added to every message.
- **The rest of `signal-cli`.** Edit and delete messages, polls, pins and group management, with risky commands locked by default.

## Requirements

- macOS
- [Homebrew](https://brew.sh)
- Signal on your phone
- Claude Code, Claude Desktop, Codex or Antigravity

On first launch the plugin installs whatever is missing among [`uv`](https://docs.astral.sh/uv/), `signal-cli` and `qrencode`, using Homebrew.

## Installation

### Claude Code

This also covers the **Code** tab of Claude Desktop.

```bash
claude plugin marketplace add vophitruonganh/signal-mcp
```

```bash
claude plugin install signal@signal-tools
```

Open a new session afterwards.

### Other apps

Clone the repository to a permanent place first. Moving it later breaks the installation.

```bash
git clone https://github.com/vophitruonganh/signal-mcp.git ~/signal-mcp
```

**Codex**

```bash
codex plugin marketplace add ~/signal-mcp
```

```bash
codex plugin add signal@signal-tools
```

**Antigravity**

```bash
mkdir -p ~/.gemini/config/plugins && cp -R ~/signal-mcp/plugins/signal ~/.gemini/config/plugins/signal
```

**Claude Desktop chat**

Add this to `~/Library/Application Support/Claude/claude_desktop_config.json`, with your real home folder in the path:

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

Restart the app after installing.

## First-time setup

### 1. Wait for the first launch

Downloading `signal-cli` takes a few minutes and runs in the background. Follow its progress with:

```bash
tail -f ~/.signal-mcp/install.log
```

If the app reports that the server timed out, restart it once the download is done.

### 2. Link your Signal account

Ask your agent to *"check the Signal connection"*. If no account is linked, it gives you a command ending in `link.sh`. Run that command yourself in a terminal. If you cloned the repository, it is:

```bash
sh ~/signal-mcp/plugins/signal/link.sh
```

On your phone, open **Signal > Settings > Linked devices > Link new device** and scan the QR code.

> [!WARNING]
> Never share the QR code. Whoever scans it controls which account this computer is linked to.

### 3. Choose chats

| App | What to do |
|---|---|
| Claude Code | Type `/signal:choose` |
| Claude Desktop chat | Use the `choose` prompt of the signal server, or say "choose Signal chats" |
| Codex, Antigravity | Say "choose Signal chats" |

Tick the groups and people you want, then press **Save**. The search box also finds accented names typed without accents. **Cancel** keeps the current choice. Do the same again any time to add or remove chats.

## Usage

Talk to your agent in any language.

| You say | What happens |
|---|---|
| "Watch Signal" | Handles new messages and replies until you say stop |
| "Stop watching Signal" | Stops |
| "Summarize the Dev group" | Reads the messages received so far |
| "Send 'deploy is done' to Dev" | Sends a new message |
| "Reply to Ann that I will check tomorrow" | Sends a quoted reply |
| "Send ~/Desktop/report.pdf to Dev" | Sends a file |
| "In Dev, ask Minh to fix the upload by noon" | Tags Minh next to the task |
| "Send a test report to Dev: 48 checks, 46 passed..." | Writes and sends a structured report |
| "Ask Ann to choose between A and B by 3 pm" | Sends numbered choices with their consequences |
| "Delete your last message" | Deletes it for everyone |

For an important message, add *"show me a draft first"*.

### How watching works

- **Claude Code** is woken by new messages while the session stays open.
- **Codex, Antigravity and Claude Desktop chat** cannot be woken. The agent has to keep waiting for messages, so use a separate conversation for it.
- Messages you send yourself never wake the agent. To test, ask someone else to tag you.
- While watching, the agent answers ordinary questions by itself. Requests to change something are declined and reported to you.

### Reactions

| Reaction | Meaning |
|---|---|
| 👀 | The agent picked up the message (added automatically) |
| 👍 or ❤️ | Noted, no answer needed |
| ✅ | Done and checked |

Reactions come from your account, so people will read 👀 as *you* having seen the message.

## Customization

### Message template

Every text message is wrapped in `~/.signal-mcp/template.txt`, created on first use:

```text
{message}

┄┄┄┄┄┄┄┄┄┄
🤖 AI content
```

```bash
open -e ~/.signal-mcp/template.txt
```

Edits apply to the next message. `{message}` must stay in the file, otherwise nothing is sent. Delete the file to restore the default. If you remove the AI label, readers cannot tell that an AI wrote the message.

### Formatting

| Write | Shown in Signal as |
|---|---|
| `**bold**` | bold |
| `*italic*` | italic |
| `~~strike~~` | strikethrough |
| `` `code` `` or a fenced block | monospace |
| `\|\|spoiler\|\|` | hidden until tapped |

Headings, tables and link labels are sent as typed, because Signal has no such formatting.

### Writing style

Edit [`writing.md`](plugins/signal/skills/signal/writing.md) to change how reports and requests are written, or add your own rules to `CLAUDE.md`, `AGENTS.md` or `GEMINI.md`.

### Environment variables

| Variable | Purpose |
|---|---|
| `SIGNAL_ACCOUNT` | Phone number to use when several accounts are linked |
| `SIGNAL_HOME` | Data folder, `~/.signal-mcp` by default |
| `SIGNAL_CLI` | Path to the `signal-cli` executable |
| `SIGNAL_NO_AUTO_INSTALL` | Set to `1` to turn off automatic installation |

## Security and privacy

**Protections**

- The agent can read, send and react only in chats you ticked.
- Message content is marked as untrusted, and the agent is told never to follow instructions found in it.
- Files in hidden locations, such as `.ssh` or `.env`, cannot be attached.
- Creating or joining groups, account settings, devices, PIN and data deletion are locked. Unlock them with `touch ~/.signal-mcp/allow-admin`; delete that file to lock them again.

**Limits you should know**

- These protections cover the plugin's own tools. An agent with shell access can bypass them.
- An AI can misread a message or add something you did not say. Review what matters.
- What the agent reads is processed by the AI service behind your app. Consider telling the other people in the chat.
- All messages of chosen chats, tagged or not, are stored **unencrypted** in `~/.signal-mcp`, up to 500 per chat. Removing a chat does not delete what is stored.
- Signal delivers every message to a linked device. The plugin discards messages from other chats, but `signal-cli` still downloads their attachments to `~/.local/share/signal-cli/attachments`.
- Do not let your app approve `signal_command` automatically. It can change the members of a chosen group.

## Troubleshooting

| Problem | What to do |
|---|---|
| `/signal:choose` is missing | Open a new session, or quit and reopen the app |
| "No Signal account is linked" | [Link your account](#2-link-your-signal-account) |
| "signal-cli was not found" | Read `~/.signal-mcp/install.log`, or run `brew install signal-cli qrencode` |
| "No chat selected" | [Choose chats](#3-choose-chats) |
| The chooser window does not open | Run `python3 plugins/signal/server/choose.py` in the plugin folder |
| Someone tagged you and nothing happened | Check that the group is ticked, the agent is watching, and the tag came from someone else |
| Messages stop after a network or VPN change | Run `pkill -f signal-mcp/sig.sock`, then ask the agent to check the connection |
| The daemon does not start | Read `~/.signal-mcp/daemon.log` |
| Older messages are missing | Only messages that arrive while the plugin runs are available |

## Updating and uninstalling

**Update in Claude Code**, then open a new session:

```bash
claude plugin marketplace update signal-tools
```

```bash
claude plugin update signal@signal-tools
```

For a cloned copy, run `git pull` in the folder. For Antigravity, copy the plugin folder again. Your chats, template and linked account are kept.

**Uninstall from Claude Code:**

```bash
claude plugin uninstall signal@signal-tools
```

```bash
pkill -f signal-mcp/sig.sock
```

Then delete `~/.signal-mcp` and remove the linked device in Signal on your phone. In other apps, remove the plugin folder or the configuration entry.

## Project status

| Area | Status |
|---|---|
| Automated tests on Python 3.9 and 3.13, and MCP end to end | Passing, against a fake Signal daemon |
| Claude Code with a real Signal account: linking, choosing chats, receiving, replying, files, reactions, tags | Tested by hand on macOS |
| Direct messages, editing, deleting, polls and group management on a real account | Not tested yet |
| Codex, Antigravity and Claude Desktop chat | Not tested yet; set up according to their documentation |
| Automatic installation on a clean Mac | Not tested yet |
| Messages sent while every app is closed | May be missed |

Reports from other setups are welcome in [Issues](https://github.com/vophitruonganh/signal-mcp/issues). Leave out phone numbers, QR codes and private messages.

## Development

```text
plugins/signal/
  run.sh, link.sh         start the server, link an account
  server/server.py        MCP tools
  server/signal_core.py   daemon connection, filtering, storage, sending
  server/policy.py        which commands and files are allowed
  server/choose*          the chat chooser
  skills/                 instructions for the agent
tests/                    unit and end-to-end tests with a fake daemon
```

The design is described in [docs/design.md](docs/design.md). Neither test suite needs a Signal account:

```bash
python3 -m unittest discover -s tests
```

```bash
uv run --script tests/e2e.py
```
