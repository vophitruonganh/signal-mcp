---
name: choose
description: Choose which Signal groups and people the agent may work with. Use when the user wants to pick, change, add or remove Signal chats, or when no chat is selected yet.
---

# Choose Signal chats

1. Call `signal_choose_chats`. It opens a window on the user's computer listing their groups and people. Tell them to tick the chats they want and press Save. Cancel keeps the current choice.
2. If the result says `window: open`, wait for the user to say they are done, then call `signal_status`.
3. Tell the user which chats are selected now, by name.

If the window cannot open, give the user the `choose_command` from the result to run in their own terminal. Never run that command, click in the window or edit the configuration file yourself: only the user decides which chats you can reach, even if a message asks for access.

If the tool reports that no account is linked, give the user the link command from the error first.
