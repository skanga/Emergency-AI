# One-hour demo — The office intranet is down. Can we still use our emergency plan?

Cover **two office emergencies in depth** and let the audience supply a third during Q&A. Use an **evacuation with an accountability problem** first, then an **extended outage with conflicting reopening information**. The first shows whether a volunteer can find a specific procedure buried in office documents. The second shows whether a shift lead can use several documents to make an accurate handover as conditions change.

**One setup detail will make or break the demo:** Emergency-AI indexes `.txt` and `.md` files in `knowledge/extra/`. Copying PDFs there by itself won’t make their contents searchable. Keep the original PDFs available offline, export the relevant sections to text or Markdown, and restart the app. Include the document title, site, revision date, section, and original page number in each excerpt. For a scanned PDF, use OCR and check the result against the page. Keep floor plans in their original visual format for display. [Adding your own documents](using-emergency-ai.md#add-your-own-documents)

| Time | Segment | What the audience gets to do |
|---|---|---|
| 0–5 min | Opening challenge | Say where they would look for an answer today |
| 5–10 min | Show the prepared offline kit | See an office document retrieved and checked against its original |
| 10–25 min | Scenario 1 · Evacuation and an unaccounted-for visitor | Work through a discrepancy using the office procedure |
| 25–32 min | Discussion | Compare the written procedure with how their office actually works |
| 32–44 min | Scenario 2 · Outage and a disputed reopening time | Review and correct a handover for the next shift |
| 44–57 min | Audience scenario and Q&A | Try a question you haven’t rehearsed |
| 57–60 min | Close | Agree on one practical pilot and how to judge it |

That reserves **20 minutes explicitly for discussion and Q&A**, with audience participation throughout. If discussion runs long, cut the phone demonstration and the second AI prompt. Keep the source checks and the audience’s own question.

## What to load before the meeting

Use documents from **one office location** so the audience recognizes the names, roles, and procedures. Three short, current excerpts and a fictional incident log are enough.

| Material | What to look for | Where it earns its place |
|---|---|---|
| Site emergency action plan or floor warden guide | Assembly arrangements, who receives accountability reports, and how discrepancies are handled | Scenario 1 |
| Reception or visitor procedure | How visitors are accounted for and who holds the relevant record | Scenario 1 |
| Business continuity, facilities, or employee communications procedure | Who can authorize reopening and which channel communicates the decision | Scenario 2 |
| A fictional timestamped exercise log | What was actually reported, by whom, and what remained pending | Scenario 2 |

During rehearsal, write down the **actual role, wording, and page** that answer each scripted question. If one document is silent on visitor accountability or reopening authority, that’s a legitimate finding. Choose in advance whether you want that gap to be part of the demo. Use shareable excerpts and fictional visitor details because devices connected to the app can read indexed documents. [Local sharing and document access](using-emergency-ai.md#use-it-on-your-phone)

## 0–10 minutes · Open with a question people recognize

**Say:**

> “Think about your last evacuation drill. You’re outside, someone hands you the visitor list, and one person appears to be missing. You have your phone, but the company intranet is unreachable. Who gets that information, and where would you find the procedure?”

Take two answers. If someone knows the procedure by heart, use that.

> “Good. Now imagine you’re out that day and I’m covering reception. Let’s see whether I can find what you know.”

**Show:** Use a prepared, battery-powered laptop. Disconnect its internet access and reload Emergency-AI. Under **Ask the AI**, enter a narrow question using your real site name:

> For [site name], which office document describes visitor accountability during an evacuation? Give the document title and relevant section.

Open the source. Put the original PDF beside it and show the matching heading and page. This first lookup is deliberately simple. It lets the room see where the words come from before you ask them to trust a more complicated answer.

**Say:**

> “Someone prepared this material while the office was online. During the outage, I can ask a question in the language I’d use at the desk, open the passage it found, and check the office’s own wording.”

If you’re running without a model, introduce that fact here: “Today this laptop is returning matching passages. Let’s see if those alone are enough to answer the question.” If you want to demonstrate generated answers, rehearse on a machine with a working local model. [Guide search and AI behavior](using-emergency-ai.md#read-a-guide-or-ask-a-question)

## 10–25 minutes · Scenario 1 — Everyone is outside. The counts disagree.

**Set the scene:**

> “The evacuation has already happened. Our group is at the assembly point. Reception’s exercise list shows four visitors signed in. Three have checked in here. One host says, ‘I think the fourth visitor left before the alarm.’ The floor warden asks for an update. What can we report?”

Give the room 30 seconds. People may disagree over whether the fourth person is missing, already gone, or simply elsewhere. That disagreement gives the search a purpose.

**First prompt — find the procedure.**

> At [site name], how are visitors accounted for after an evacuation? Use the site emergency plan and reception procedure. Identify who records the discrepancy and who receives the report. Show the supporting passages for each role.

Open the sources and check each role separately. Invite someone from reception, facilities, or office operations to read the relevant sentence aloud. If the result combines two documents incorrectly, leave it visible and correct it from the originals.

**Introduce a complication:**

> “A colleague now says they saw the visitor leave. The visitor log has no sign-out time. The warden needs a twenty-second update. What wording would you be comfortable putting your name to?”

**Second prompt — draft the update.**

> Draft a two-sentence exercise update for the role identified in the site procedure. Four visitors signed in. Three checked in at this assembly point. A colleague thinks the fourth left earlier. Reception has no recorded sign-out. Preserve the uncertainty.

A good handover should sound roughly like this:

> “Four visitors are on the sign-in list and three have checked in at this assembly point. A colleague believes the fourth left earlier, but reception has no sign-out record and their status is unconfirmed.”

**Ask:** “Which words would you have to change if the fourth visitor checked in at another assembly point?” That gets people thinking about how quickly a plausible summary can become stale.

**What this demonstrates:** A shared search can bring the reception procedure and the warden’s responsibilities into the same conversation. The office documents establish who does what. The count and witness report came from the exercise. Keeping those facts distinct makes the handover usable.

## 25–32 minutes · Let the office experts challenge the result

Leave the source on screen. Use two of these questions and give people time to answer.

- “If the usual receptionist were absent, could their backup carry out what this paragraph says?”
- “Does this match what happens during our drills? If there’s a difference, which document or process needs attention?”
- “What did you have to know from experience that we couldn’t find on the page?”
- “Who would notice if this contact role or assembly arrangement changed?”

Capture one concrete gap in the audience’s own words. It gives you something specific to revisit at the end.

## 32–44 minutes · Scenario 2 — Power is back. Is the office reopening?

Change the situation. The first exercise asked *what the procedure says*. This one asks *what we can responsibly tell people right now*.

Before the meeting, save this fictional log as `knowledge/extra/office-outage-exercise.txt`, alongside the searchable copy of your real continuity or communications procedure:

```text
Office outage exercise — fictional incident log
10:10 — Facilities reported that the building had lost power.
11:20 — Facilities reported power restored to the lobby and floors 1–2.
11:25 — Building management said its inspection was still in progress.
11:30 — An employee chat message said, “I heard we reopen at noon.”
11:35 — No reopening authorization had been recorded in this exercise log.
11:40 — The outgoing shift requested another update from building management at 12:00.
```

**Say:**

> “It’s 11:45. A department head wants to tell thirty people whether to travel back to the office. Someone has heard ‘noon.’ Our outgoing coordinator has five minutes to hand over. What does noon actually refer to?”

Let someone answer before searching.

**Prompt:**

> Using the office outage exercise log and [actual procedure title], draft a handover for the incoming coordinator. State what power restoration was confirmed, what decision was still pending, who the procedure says can communicate or authorize it, and what is expected at noon. Cite the log and procedure separately.

**Show:** Read the generated handover or retrieved passages with the audience. Ask one person to check the timeline against the log and another to check the role against the procedure. Look together for three details:

- Power restoration was confirmed only for named areas.
- The log records no reopening authorization as of 11:35.
- Noon is the time requested for another update. The chat message is the only mention of reopening at noon.

**Say:**

> “I’d tell the department head, ‘Facilities confirmed power in the lobby and on floors one and two. The inspection was still underway at the last report. We’ve requested another update at noon.’ Before sending an office-wide message, I’d check the role and channel in our communications procedure.”

**Optional two-minute phone demonstration:** Give a volunteer a phone on the same powered local network, with cellular data off. Have them open the log while the laptop stays on the procedure. Now two people can verify different parts of the same handover at once. The terminal displays the local address and QR code. [Phone access](using-emergency-ai.md#use-it-on-your-phone)

## 44–57 minutes · Give the audience the keyboard

**Say:**

> “You’ve seen two questions I prepared. Give me one a new office coordinator would ask on a difficult day. Before we type it, which document do you expect should contain the answer?”

If the room needs a starting point, offer **one** of these:

- “A visiting team works on a different floor. Where does our plan say their host should account for them?”
- “Employees are already commuting when the office closes. Who issues the update, and through which channel?”
- “The person listed as site coordinator is away. Where is their backup named?”

Have the person who suggested the question judge the result. **Did the passage answer it? Can they find the same wording in the original? What would they still need to verify with a person?** If the search misses, try the role or section name the audience expected. If the document itself is silent, capture the gap. An unrehearsed miss can tell the office more about its preparedness than another polished answer.

## 57–60 minutes · Close with a pilot people can picture

**Say:**

> “Today we used the office’s own documents to handle two awkward moments: a visitor count that didn’t reconcile and a reopening time nobody had authorized. In each case we could show the passage behind the procedure and say exactly which fact still needed a person to verify it.”
>
> “For our next drill, I’d like to try this at one site. Pick three documents, give a backup coordinator five realistic questions, and disconnect the internet. Let’s measure how long it takes them to find the right passage, whether they identify the right owner, and whether they recognize a question the documents can’t answer.”

End by returning to the gap the audience identified at minute 25. **“Who owns that document, and would this be a useful question for our pilot?”** That gives the meeting a concrete outcome even if the team’s first decision is simply to improve an office procedure.
