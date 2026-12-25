# Signal plugin design

**Purpose:** let agents in Claude, Codex and Antigravity work with Signal.

**Shape:** one Python stdio MCP server plus a manifest per app, on top of the `signal-cli` daemon.

**Decisions**
- Only chats the user picks in the `signal_choose_chats` window or with `choose.py` (the agent cannot pick).
- Groups wake the agent on a tag or reply; direct messages from chosen contacts always do.
- Features beyond receiving and sending go through `signal_command` instead of being reimplemented.
- `policy.py` enforces chosen targets, refuses hidden files and locks risky commands.
- Message content is untrusted data. Every sent message is wrapped in the user's template, which labels it as AI content by default.
- Messages handed to the agent get a 👀 reaction in code, so it does not depend on the agent.
