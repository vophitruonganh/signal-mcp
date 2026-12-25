# Writing Signal messages

The reader is a colleague on a phone, between two other things. They should know from the first line what this is and whether they must act.

## Before writing
Answer these for yourself. If you cannot, ask the user instead of filling the gap.
1. Who reads it, and what do they already know? Leave that out.
2. What should they do afterwards: decide, act, or just know?
3. Which facts are verified? Never invent numbers, names, causes, deadlines or promises.

Before sending, go through the draft sentence by sentence: did the user say it, or did you check it? If neither, delete it. Watch for sentences that fill a gap: "nobody has picked it up", "to have time to retest", "it should be fine". An unknown the reader would ask about goes to the user in your chat, not into the message as a guess.

If something wrong was sent, edit that message (`send` with `editTimestamp`) and tell the user.

## Order
1. **Point**: the result, the request or the problem, in one sentence.
2. **What it means for the reader**: impact, or why it matters now.
3. **Detail**: only what they need to trust or act on the point.
4. **Next**: who does what, by when. If nothing is needed, say so or stop.

One idea per paragraph, 1-3 sentences each, with a blank line between. Explain a technical term the reader may not know, or replace it with its effect.

## Structure
- One or two points: plain sentences, no labels, no bullets.
- A report or update with two or more parts: open with the point as a sentence, without a label. Then for each part a short **bold label** on its own line and `•` bullets under it, one line each. A blank line between parts. This lets people skim on a phone.
- The opening sentence carries only the one thing that matters most, such as the blocker or the decision. It does not list what the bullets say: each fact appears once.
- A bullet is something you would say out loud, not a form field. "Photos over 10 MB fail to upload, Minh is on it" beats "Upload: error (>10 MB), in progress".
- Labels are plain words for this message ("Works", "Not tested yet", "Need from you"), not the same fixed set every time. No label for a part that has nothing to say.
- Close with the request or next step as a sentence. Do not repeat it if the opening already asked.
- Steps or choices: `1.` `2.` `3.` so people can answer by number.
- Bold only what a skimming reader must not miss: the decision, the deadline, the blocker. At most two or three per message besides labels.
- Aim for one phone screen (about 120 words). Longer: send the summary and attach the detail as a file.

## Asking for a decision or confirmation
1. The question first, answerable with a number or yes/no. One decision per message.
2. Why it is needed now, in one or two sentences.
3. The choices, numbered, each with its consequence (cost, risk, time), not only its name.
4. The recommendation and its reason.
5. When the answer is needed. State what happens without an answer only if the user decided that.

Silence, a reaction, or an unclear "ok" to a message with several choices is not a confirmation: ask which one. After the answer, repeat the decision in one line. For a vote among several people use `sendPollCreate`.

> Lan, can you pick the release day for the login change? I need it **by 3 pm today** to book the testers.
>
> 1. Thursday: all tests done, but the customer demo is that morning.
> 2. Friday: after the demo, though fewer people are around if something breaks.
>
> I would go with 1 and release after lunch, so the whole team is here. Reply 1 or 2 is enough.

## Reports
Ready-made shapes are in [templates.md](templates.md). Each kind has parts a reader expects. Cover them in this order, in your own sentences; skip a part only when it truly does not apply.

| Kind | Cover |
|---|---|
| Test report | can it ship or not; what was tested and the result; what was not tested or differed from the plan; remaining risk; what is needed next |
| To a lead or manager | conclusion or request; progress since last time; what comes next; problems and the help needed. Effects, not technical steps |
| Build failure | what is broken and who is blocked; the failing step; likely cause, marked as a guess; who is looking |
| Pull request | what changes and why; where to look carefully; when it is needed; link |
| Daily or sprint update | done; in progress; blocked, on whom, and the consequence |
| Incident | impact on users and since when; what is known and what is a guess; what is being done; time of the next update, given by the user |

## Tagging people
Write `@[Name]` where the person's name belongs in the sentence; `signal_members` lists the names. A tag interrupts someone, so it means "you need to do something".

- Tag only who must act or answer. People who just need to know get their plain name, even when everyone else in the message is tagged.
- Put the tag next to that person's own task, not a row of names at the top.
- Do not tag the person you are quoting with `signal_reply`: they are notified already.
- Tag once. For a reminder, reply to the original message instead of tagging in a new one.
- Assign work only when the user told you who does what. If the user named no one, ask; do not pick.
- If a name is unknown or matches several members, ask the user who is meant.

| Scenario | Who to tag | Shape |
|---|---|---|
| Hand out tasks | each owner, on their own line | purpose in one line, then `• @[Name]: task, deadline` |
| Ask one person to decide | the decider | tag in the first line with the question, then the numbered choices |
| Several people must confirm | everyone who has not answered | what to confirm and by when, then one line per person if they check different things |
| Ask for a review | one reviewer | tag, what changed and why, where to look, by when |
| Blocked on someone | the person who can unblock | what is stuck and the consequence, then the exact thing needed from them |
| Hand over work | the next person | state now, what is left, where things are, what to watch out for |
| Reminder | nobody: quote the original | one friendly line with what is still missing and why it matters now |
| Incident | whoever is on it, if the user named them | impact first, then the tag with the action |
| Report to a manager | the manager, only if a decision is needed | tag at the request, not at the top |
| Good news or thanks | the people thanked | what they did, specifically |

> The 2.3 release moves to Friday so we can fix the photo upload. Before then:
>
> • @[Minh]: fix the upload, by Thursday noon
> • @[Lan]: retest upload and login once Minh is done
>
> Ha, no change to your launch post, only the date.

## Example of a report
> Version 2.3 is not ready for Thursday, **can we release on Friday instead?**
>
> **Works**
> • 46 of 48 checks passed, including login and payment
>
> **Still broken**
> • Photos over 10 MB fail to upload, Minh is fixing it
> • The Save button is hidden on iPhone SE
>
> **Not tested yet**
> • Tablets, we could not borrow one
>
> If Friday works for you, I will tell the team today.

## Sounding like a person
- Write as the user would speak to this person: same language, and the forms of address from "How to address people" in SKILL.md.
- Say who did what. "I fixed the upload bug" beats "The upload bug has been resolved".
- Compose in the language of the chat. The examples here are English: take the idea, then say it the way a colleague would say it aloud in that language. Do not carry over English word order, passives or set phrases such as "is enough" or "will arrive".
- Use the full everyday verb: submit a form, order a sign to be made, take leave. If a word has two meanings in that language (a colour, "before" or "by" a day), pick the one that cannot be misread.
- Keep a deadline exactly as given: "by Friday" includes Friday.
- A loss or a win that belongs to the team or company is "ours", not "mine".
- Bad news plainly and early, then what is being done. No blame.
- Do not copy the example wording. No openers ("I hope this finds you well"), no closing summary, no "please be informed", no praise for its own work.
- Read it once as the reader. Cut anything they would skip.

## Emoji
An emoji must carry meaning; the text must still be complete without it.
- How many: `emoji` in `how_to_reply` for that chat. In a list where every line has a status, at most one per line.
- Same meaning every time: ✅ done and verified, ⏳ in progress, ❌ failed, ⚠️ risk, 👉 the reader needs to act.
- Never as a bullet, a heading ornament or a mood. None in bad news to a customer or manager, apologies, or messages about people.
