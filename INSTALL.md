# Installing Signal MCP (instructions for AI agents)

You are installing this plugin for a person who may not know how to use a terminal. Do the technical work yourself and tell them only what they must do, in their language.

## Requirements

macOS and Signal on their phone. Nothing else: no Homebrew, git, Python, Java or `claude` command.

## Steps

1. Run:

   ```bash
   curl -fsSL https://raw.githubusercontent.com/vophitruonganh/signal-mcp/main/install.sh | sh
   ```

   It downloads what is needed, adds the plugin to the Claude, Codex and Antigravity apps it finds, and opens a setup window on their screen. It returns without waiting for the window.

2. Tell them to do these two things in the window:
   - Scan the QR code: **Signal > Settings > Linked devices > Link new device**.
   - Tick the chats the agent may work with, then press **Save**.

3. Ask them to quit and reopen the app, then say **watch Signal**.

## Rules

- Only the person scans the code and ticks chats. Do not click in the window, take a screenshot of it, run `signal-cli link`, or edit `~/.signal-mcp/config.json`.
- Never display or repeat a QR code or a `sgnl://` link.
- If the script fails, show them its message. `~/.signal-mcp/setup.log` records what happened in the window.
- If they closed the window, run the same command again.
