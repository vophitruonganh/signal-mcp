# Message templates

`style` in `how_to_reply` decides:
- **Auto**: pick the template that fits. For a short answer or ordinary chat, use none.
- **A template's name**: use it for every report-like message in that chat. A short answer stays a short answer.
- **No template**: plain sentences, no labels.
- **`template_example`**: the user's own template. Keep its order, labels, emoji and tone; replace the content. It is a pattern, not facts.

`emoji` decides how many of the emoji below to keep:
- **None**: drop them all.
- **Light**: keep only the one that carries the result, in the first line.
- **Lively**: as shown, at most one per line.

Each emoji has one meaning everywhere: ✅ done, ⚠️ risk, ❌ failed, ⏳ in progress, 👉 you need to act. None in an apology or in bad news to a customer.

A template is a shape. Write the sentences for this reader, drop any part you have nothing true to say about, and follow [writing.md](writing.md) for order, length and tagging. Labels are in the language of the chat.

## Who reads it

The shape stays; the wording changes with the reader.

| Reader | Write it like this |
|---|---|
| The user's manager | Conclusion first, then a suggestion and one clear question. Effects, not technical steps |
| A colleague on the same team | Short and warm. Say what you need and by when |
| Another department | Add one line of context. No team slang or internal names |
| Someone who reports to the user | The result that is needed, who does it, by when. Leave room for questions |
| A customer or partner | Polite and calm. No internal details, and no promise the user did not make |

## Updates

### Status update
Progress of a day, a week or a project; also test results.
> ✅ The new checkout is live for half of the shops.
>
> **Done**
> • ✅ Payment by card and transfer
>
> **In progress**
> • ⏳ Refunds, finished by Wednesday
>
> **Stuck**
> • ⚠️ Invoices wait for the tax template from accounting

### Incident
Something is broken and people are affected now.
> ❌ Customers cannot log in since 9:40.
>
> **What we know**
> • The sign-in service ran out of space
> • Orders already placed are safe
>
> **What is happening now**
> • ⏳ An is freeing space, then restarting it
>
> Next update at 10:30.

Give a time for the next update only when the user gave it. Mark a guess as a guess.

### Delay
A date or a plan slips, or there is other news the reader will not like.
> ⚠️ The March report will be ready on Thursday, not tomorrow.
>
> Two branches sent their numbers late, and I want to check them before you use them. The sales part is final, so you can work with that today.

The new date and the reason come from the user.

### Done
Something the reader was waiting for is finished.
> ✅ The guest Wi-Fi works again on floor 3.
>
> The router was replaced this morning. If your laptop still does not connect, forget the network and join again.

Only when it was checked, and say that it works now. Otherwise use Status update.

## Asking

### Task request
Give or ask for a piece of work.
> 👉 @[Lan], can you check the supplier contract before noon tomorrow?
>
> They changed the payment terms. Please look closely at page 4.

### Decision request
Someone must choose or approve.
> 👉 Which day do we move the office? I need it by 3 pm to book the movers.
>
> 1. Thursday: cheaper, but the team loses a work day
> 2. Saturday: nobody loses a day, 2 million more
>
> I would take 2. Reply 1 or 2 is enough.

### Missing information
You cannot go on without an answer.
> 👉 I can book the trip as soon as I have two things:
>
> 1. Your name as written on your ID
> 2. Morning or evening flight on the 12th?

Ask everything in one message. Never ask for a password, a code or a card number.

### Reminder
Something is still open and the date is near.
> A small reminder: the expense forms close **on Friday at 5 pm**, and yours is the last one I need. Is anything holding you up?

Reply to the original message. Assume they forgot, not that they ignored it.

### Feedback request
You want an opinion on something.
> 👉 Could you look at the new welcome page and tell me what is unclear? Ten minutes is enough.
>
> I am least sure about the first paragraph. Comments by Wednesday still make it into this version.

## Meetings and teamwork

### Meeting invite
Invite, confirm or move a meeting.
> 👉 Can we meet on **Tuesday at 2 pm** for 30 minutes to choose the new supplier?
>
> Please read the two offers first. If Tuesday does not work, Wednesday morning is free too.

Moving a meeting: say the old time and the new one. Offer only times the user gave.

### Meeting recap
After a meeting or a long discussion.
> We go with supplier B, starting in February.
>
> **Decided**
> • One-year contract, paid every three months
>
> **To do**
> • @[Lan]: send the contract by Thursday
> • @[Minh]: tell supplier A by Friday
>
> **Still open**
> • Who trains the shops

Only decisions that were really made. A proposal nobody answered is still open.

### Handover
Someone else takes over.
> 👉 @[Tom], the newsletter is yours from today.
>
> **Where it stands**
> • ✅ The January issue is sent
> • ⏳ February has three of five articles
>
> **Watch out for**
> • ⚠️ The print shop needs the file two days early
>
> Everything is in the Newsletter folder.

## Replies

### Received
A request arrived and the answer takes time.
> Got it, thank you. I have the invoice and the photo, that is all I need for now. I will write here when it is checked.

Say when only if the user gave a time.

### Away
The user is off, travelling or outside working hours.
> I am off until Monday the 12th and will read this then. If it cannot wait, Ha can help with orders.

Only what the user told you to share. Never the reason or the place on your own.

### Polite no
The user turned something down.
> Thank you for asking. I cannot join the Friday call, that day is full. I can send my notes on Thursday, or join next week. Which helps more?

The no is in the first two sentences. Offer another way only if there is one.

### Apology
The user's side made a mistake, or someone complains.
> You are right, we sent the wrong size, and I am sorry about that.
>
> The correct one goes out today. You can keep the first one, no need to send it back.

Name the mistake, then the fix. No excuses, no emoji. What is offered comes from the user.

### Right person
Someone else can answer better.
> Contracts are with Ha, who can answer this properly. @[Ha], Nam asks whether the discount still counts after March.

Repeat the question, so nobody has to ask twice.

## People

### Announcement
News for a whole group.
> The office is closed on Friday for the move.
>
> **For you**
> • Take your laptop home on Thursday
> • Meetings on Friday stay online
>
> Questions go to Ha.

### Thanks
Thank, praise or congratulate.
> @[Minh], thank you for staying late on Tuesday. The shop opened on time because the labels were ready.

One specific thing they did and what it changed. No list of adjectives.

### Welcome
Someone new joins, or two people meet for the first time.
> Everyone, this is Mai. She joins the finance team today and takes over supplier invoices from Tom.
>
> Mai, Tom shows you the tool this week. Ask anything in this group.

Pronouns and personal details only as the user gave them.
