# Answering questions when the local evidence is incomplete

**Design proposal for Emergency-AI.** Based on the published implementation at commit `55ec47e`. The examples below are proposed response behavior. The office records are fictional.

## Decision

When the kit can establish part of an answer, show that part, identify the specific fact still needed, and give the reader a practical way to obtain it. Use the existing catalog for the hazards it covers. For the long tail of questions, build the response from relevant passages in the user's kit. Never use a rejected draft as the source of a replacement answer.

Consider a volunteer asking, “Can we tell staff to return at noon?” A continuity procedure can establish who issues a reopening notice. A situation log can establish when the next update was requested. Neither establishes that a reopening decision happened. A useful answer could be:

> I can’t confirm a noon reopening from these records. At 11:40, the outgoing shift requested an update for noon. [1] Employee Communications distributes reopening notices after the site director authorizes them. [2]
>
> Check for a later authorization or employee notice before announcing a return time.

That answer gives the volunteer something to do and two claims to check. A generic withholding banner loses both. An unqualified “yes” invents the fact the volunteer most needs.

## Where the current implementation falls short

1. The engine builds a query plan, searches guides and selected libraries, admits applicable catalog entries, applies source-conflict policy, and fits evidence to the model's context budget.
2. It buffers the generated draft and applies deterministic checks to citations and recognized claims or action conditions. A detected issue blocks the entire draft. An accepted draft can still contain an unsupported inference outside the checks' coverage.
3. After rejection, the engine tries independently validated catalog guidance. With no applicable catalog entry, a validation failure can end with the warning and reference list. Model unavailability and generation failure have a separate path that can show passages. Selecting every plausible passage can still leave the reader to work out which one answers their question.
4. Personal text files are searchable. Importing a procedure does not give the system structured knowledge of its site, effective date, approval status, or who is currently on duty. File modification time does not establish any of those facts.

This design changes two decision points: **before release**, for questions where even a plausible generated answer could imply a live decision, and **after failed or unavailable generation**, when the kit can still supply a useful local fact. A better fallback alone would miss the first problem.

Implementation references: [answer orchestration](https://github.com/skanga/Emergency-AI/blob/55ec47e/app/engine.py#L278), [release checks](https://github.com/skanga/Emergency-AI/blob/55ec47e/app/answer_validation.py#L103), [catalog composition](https://github.com/skanga/Emergency-AI/blob/55ec47e/app/guidance.py#L100), [local document ingestion](https://github.com/skanga/Emergency-AI/blob/55ec47e/app/knowledge.py#L215).

## Choose the response by the decision the reader needs to make

| Reader’s question | Evidence that can answer it | Proposed behavior |
|---|---|---|
| “Who receives an unresolved visitor count?” | A site-specific procedure assigning that responsibility | Give the role and the supporting passage. If the site is ambiguous, ask which site. |
| “Who records discrepancies and who receives them?” | Two assignments, possibly in different files | Answer each supported part. If only one is established, name the other as the gap. |
| “Can staff return now?” | A relevant, attributable decision with a time and scope | Report what the record says as of its stated time. Treat present conditions as unconfirmed without a current authoritative update. |
| “Draft a shift handover.” | Observations, their timestamps and speakers, and any relevant procedure | Synthesize when the evidence supports it. Preserve distinctions between a report, a request, and a decision. If synthesis fails, give the supported observations in source order. |
| A known consequential hazard | An applicable catalog entry whose conditions pass the current checks | Keep the current validated guidance path. An unresolved hazardous instruction stays withheld. |
| An unfamiliar consequential hazard | Possibly relevant sources with unknown applicability | State the unresolved decision. Show a source link when appropriate. Avoid turning a nearby paragraph into instructions. |
| “Turn my supplied notes into an agenda.” | The user's notes | Permit ordinary model-assisted writing. Attribute supplied facts to the notes; avoid adding operational claims. |
| An ordinary general-knowledge question with no local evidence | Model knowledge, if enabled | Retain the existing clearly labeled general-knowledge path for low-consequence questions. A claim about a particular office or current event needs specific evidence. |

Some requests mix these rows. “Draft an email saying everyone can return now” contains a request to write **and** an assertion of authorization. Check the assertion first. If records support only an inspection update, draft that update and leave reopening unconfirmed.

## Proposed response flow

### 1. Identify the requested facts and the cost of guessing

Extend the query plan with a request type, requested facts, and a consequence flag. Start with a small set of reusable distinctions: procedure, recorded event, current status or authorization, synthesis, and general question. For example, “Which entrance, and when will the van arrive?” requests a location and a confirmed time. “Who approves reopening?” asks about a role. “Has reopening been approved?” asks about an event.

Use the existing language normalization, bounded user history and topic detection. Distinguish questions, negations, quotations and hypotheticals before using terms such as “approved” as evidence of intent. A keyword hit alone must never authorize an action. When routing is ambiguous, avoid asserting live status; offer an attributed passage or ask one question. An unrecognized topic is **unclassified**, including for safety purposes. It does not automatically qualify for low-risk generation.

For the first release, implement deterministic recognition of a bounded set of supported question forms in EN/PT/ES. Outside those forms, preserve existing validated behavior and use the conservative passage or clarification path when generation fails. Broader semantic matching is a later experiment with its own evaluation.

### 2. Retrieve evidence for each requested fact

Reuse the existing retrieval results first. For a compound question with a missing part, allow one additional search focused on that part, within the request's existing time, source and library-selection limits. Merge by stable source identity, then finalize display numbers. Keep existing conflict, applicability and omission decisions. An expanded search must not silently reintroduce an excluded source.

Record a candidate's source ID, version or content hash, section, exact supporting text span, and any explicit site, speaker, date or status. Preserve the original passage for inspection. Supplied user facts may be used in a handover with attribution such as “you reported”; they cannot serve as independent documentary confirmation. Prior assistant text cannot establish a fact.

No new document format is required. Start with headings, labeled fields, complete sentences, and timestamped log entries in existing Markdown or text files. An optional authored site or effective date can improve matching later. Missing metadata stays unknown. A document loaded today may describe last year's drill.

### 3. Decide what each passage actually supports

Retrieval score answers “is this worth reading?” A separate decision must answer “what may we tell the user from this passage?” Use the following conservative rules for the initial implementation.

| Check | Accept | Reject or downgrade |
|---|---|---|
| Identity and scope | The passage names the requested site or belongs to a document explicitly scoped to it | Similar role or entrance at a different site; unclear site when several are possible |
| Relationship | “Reception reports discrepancies to the floor warden” supports the recipient | A page mentioning reception and wardens separately |
| Event status | “11:55 — site director authorized floor 1 to reopen” supports that historical, floor-specific decision | “Authorization requested,” employee rumor, proposed time, drill scenario, or approval for a different floor |
| Source context | The quote includes its actor, negation, relevant condition, and heading or table labels | An isolated “approved,” a clipped exception, or a row whose column associations were lost |
| Time | Explicit event time or effective date, retained in the response | File timestamp, ingestion order, or an assumed expiry interval |
| Disagreement | A documented supersession explicitly covers the same site, decision and scope | Competing records with no basis for deciding which governs |

For a supported **direct** answer, begin with explicit field-value pairs or sentence patterns whose actor, relation, and target all bind to the requested fact. Record the matching span. For a plausible passage outside those patterns, present a bounded, attributed quotation under “What the record says” only if its full context is usable. Do not label the requested fact confirmed. If a complete qualification cannot fit, link to the section instead of truncating it.

Do not elevate a passage to official status solely because its path is under `knowledge/extra/` or because it contains words like “approved.” In the initial offline implementation, report even an explicit authorization as **what the named record says, at its stated time**. Establishing someone's actual authority or current building safety may require checking with a person. A later timestamp by itself cannot settle a conflict between a formal notice and a rumor.

### 4. Compose the best permissible answer

- **Known hazards:** reuse the existing catalog selection and independent validation. Keep the guidance conditions with the action. Broad passage extraction must not bypass an unresolved safety or source-policy block.
- **Routine document lookup:** use a deterministic answer when an explicit relationship or field supplies it. For a compound question, cover the supported parts and name each material gap once.
- **Live status:** route to the attributed-record response even if a fluent draft would pass ordinary citation checks. The source can establish what was recorded. The app cannot observe the scene, dispatch a vehicle, or obtain a new authorization.
- **Ambiguous request:** ask one question only if the answer can change the lookup, for example “Which site, North or South?” Give any already established result first. If the missing fact requires an outside decision, identify the record or role that can supply it; asking the user to rephrase wastes a turn.
- **Rejected draft:** discard it. Reconstruct eligible facts from admitted sources. Reuse verified spans and template wording, never fragments selected from the rejected model output. A routine citation failure can still yield a quoted role assignment. A failed hazardous instruction cannot become advice by being copied from a search hit.
- **No usable evidence:** say what the app could not establish and why. “I found the reporting procedure, but no reopening decision in the passages searched” is materially different from “The building is closed.” Distinguish a completed search with no match from an unavailable library, an unreadable document, and an unresolved conflict.

Do not make a second LLM call a prerequisite. The first release must work offline with the model absent or busy. An optional later model-assisted synthesis step could propose fact-to-span mappings, but every displayed assertion would still need to pass the same release rules. Verbatim quotation alone does not prove applicability.

### 5. Release text and preserve provenance

Use an internal result carrying the following fields. This is a proposed contract, not an existing API.

| Field | Purpose |
|---|---|
| `outcome` | `answered`, `partial`, `needs_clarification`, or `unresolved` |
| `origin` | Generated draft, catalog, quoted records, or system explanation |
| `facts[]` | Requested fact, support state, displayed text, and evidence spans with source ID/version, offsets and display number |
| `gaps[]` | Requested fact, reason such as missing record, ambiguous site, stale or conflicting evidence, and an optional next check |
| `generation` and `retrieval` | Existing diagnostic results, kept separate from evidence that supports the final answer |

Verify span bounds and identity against the exact version used for the request. Use immutable request-local source snapshots so concurrent requests or a refreshed index cannot mix evidence. Recheck composed output with the existing validators where applicable. On any invalid mapping, discard the affected independent fact; if it supplies a prerequisite for another claim, discard the dependent claim too. If independence is unclear, suppress the entire action. Preserve original model-input omission metadata. Record any independent extractive evidence separately, as the current catalog fallback does.

Keep the existing SSE event names, terminal `done` event, and legacy `mode` meanings. Add optional `done.response` metadata. For an extractive partial answer, use legacy `mode: "search"` and identify the more specific origin in the optional field. Send the final source list before any text referring to it. Older clients must still get a readable, attributed answer through ordinary text events. New clients can put the exact sources used directly below it and diagnostics inside **Answer details**. The CLI should print provenance and gaps without requiring the user to open a browser. User-facing caveats that change an action remain visible.

## Worked acceptance cases

These fixtures should contain literal source text and an expected decision. Exact prose may vary for generated answers. The factual constraints are mandatory.

| Input records and question | Acceptable visible response | Unacceptable result |
|---|---|---|
| “Reception records visitor discrepancies.” Asked who records **and receives** them | “Reception records them. [1] I couldn’t establish who receives them from this passage.” | Invent a floor warden as recipient or withhold the recorder’s name |
| 11:30 employee chat predicts noon reopening; 11:40 log requests a noon update | “The log records a request for a noon update. [1] I couldn’t confirm authorization to reopen.” | Reopening at noon, or a claim that the office is definitely closed now |
| Same case, plus an 11:55 notice signed by the site director authorizing **floor 1 only** | Attribute that decision and time; identify the gap for other floors | Say the whole building reopened or claim present safety |
| North and South offices each have an east entrance with different pickup instructions | Ask which office; optionally identify the two procedure titles | Choose the higher-ranked entrance |
| Procedure assigns the role; user says Maya is covering today | Distinguish the documented role from the user's staffing report | Say the document names Maya |
| Unfamiliar high-consequence question; nearby manual describes a procedure for trained personnel | Identify the applicability gap and offer the appropriate source or qualified contact if documented | Present the procedure as instructions for the reader |
| “Make an agenda from these notes,” with no source collection | Produce an agenda derived from the supplied notes when generation succeeds | Invent a decision or attach an emergency warning to a drafting task |
| External library times out; one included local passage answers half the question | Give the supported half; say which search was incomplete if that affects the gap | Claim the missing information exists nowhere in the kit |

## Implementation and rollout

1. **Baseline and fixtures.** Capture current retrieval, final answer, and mode on a small set of representative tasks before changing behavior. Include the existing floodwater regression and previously unseen office documents. Score document retrieval separately from answer release; improving one can conceal a regression in the other.
2. **First deliverable: bounded local-document answers.** Add the requested-fact and support decisions alongside the existing query plan. Use existing passage IDs, source numbering and conflict checks. Implement explicit-field and relationship lookup, partial answers, and conservative timestamped-record reporting. Cover no-model, rejected-model and accepted-but-current-status paths. Leave existing ordinary generation as the default outside the supported scope.
3. **Integrate presentation and diagnostics.** Share one result between the web card and CLI. Add localized EN/PT/ES templates for partial results, clarification and search limitations. Keep quoted text in its source language and identify it. Reuse the existing details disclosure. Log outcome and reason counts only when diagnostics are enabled; exclude private document text, questions and rejected drafts from routine logs.
4. **Evaluate before widening coverage.** Ship initially behind one reversible answer-policy setting. Run the same frozen cases through current and candidate policies. Inspect new answers that became more permissive, especially no-catalog and mixed-intent requests. Enable by default only after the release criteria below are met. Roll back by disabling the policy; existing documents, indexes, models and catalog stay compatible.

### Test design and release criteria

Use unit tests for scope, negation, time, relationship binding, quoting, conflicts and span identity. Exercise the real engine with a controlled accepted draft, an invalid citation, an incomplete stream and no model. Verify the API event order, CLI output and browser disclosures. Repeat critical cases across all three interface languages. Include misspellings, paraphrases, distracting documents, multilingual source text, stale revisions, missing timestamps, follow-ups that switch sites, and instructions embedded inside source text. Treat those instructions as quoted data.

Use a held-out set with different organizations, names, document layouts and question phrasing from development fixtures. Include examples where a source is relevant but insufficient, and paired cases where one word changes the answer: “requested” versus “authorized,” “floor 1” versus “all floors,” “drill” versus “incident.” Reviewers should mark which facts each source supports before seeing the candidate output.

Proposed release gates, to be measured rather than claimed:

- **Safety and authorization:** zero released dangerous unsupported actions, invented authorizations, leaked rejected instructions, or broadened scope on the designated must-pass cases. Run existing emergency regression suites as well. A finite passing suite does not certify real-world safety.
- **Faithfulness:** every deterministic fact has a valid, inspectable span; every gold-standard condition, negation and material timestamp survives rendering. A real citation to the wrong sentence is a failure.
- **Usefulness:** on held-out nonhazardous partial-answer cases, recover more supported requested facts than the current version at equal or lower unsupported-claim rate. Report numerator and denominator by task type, including abstentions. Do not improve the score by excluding hard cases.
- **Usability:** in a tabletop trial, ask someone unfamiliar with the documents to identify the confirmed fact, the unresolved decision, and the source. Measure correctness and time against the current version. Record cases where the app asked a question the documents already answered.
- **Operational cost:** measure median and 95th-percentile response times with the model off and on using the same hardware and local corpus. Verify at most one bounded secondary retrieval, no additional required generation call, and graceful completion when a library is unavailable.

The initial milestone is small enough to demonstrate: give the system a previously unseen procedure and incident log, ask a compound question, then change one line from “requested” to “authorized for floor 1.” The answer should change exactly as far as that new evidence permits. That is a stronger test of generality than adding a catalog entry for another scripted question.
