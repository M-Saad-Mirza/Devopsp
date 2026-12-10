# Evaluation walkthrough

Use fictional data and the explicitly created demo accounts. Read this guide once, then explain the system in your own words. It is more useful to show one complete, understood workflow than to list screens without demonstrating the rules.

## What to say first

“Handover AI keeps a project's documents and reviewed meeting knowledge in one workspace. An authorized team member asks a question, the backend retrieves the relevant current content, and the local model produces an answer with source references. Employees may add files directly, but a project manager must approve their replacements and deletion requests.”

The app separates three responsibilities: the interface collects the action, the FastAPI server checks permissions and stores the result, and local AI services process approved project knowledge. PostgreSQL is the record of truth for permissions and versions; Chroma stores embeddings used for semantic retrieval.

## Before the evaluation

Start PostgreSQL and Ollama, then `start.ps1 -Desktop`. Open Settings and confirm model readiness. Use a short English recording for the audio demonstration. Initial model preparation should be completed before the evaluation; first-time downloads are not part of an ordinary user workflow.

The demonstration usernames are `demo.admin`, `demo.pm`, and `demo.employee`. Their initial password is `HandoverDemo!2026` when `--demo` was selected. Use a different browser profile or sign out between roles. The session is scoped to the current browser/Electron window.

## 1. Administrator: users and project access

1. Sign in as `demo.admin`.
2. Open **Users** and show the three roles. Explain that disabling a user blocks subsequent authenticated operations.
3. Open **Projects**, select the demo project, and show its members.
4. Explain that an employee or PM without project membership cannot open its protected resources, even if they know an ID or URL.
5. Show activity records. The administrator supervises access and company activity; this role does not upload files or approve document edits.

If you create an additional test user, assign them to one project and verify they see only that project. Keep the default demo credentials out of any real deployment.

## 2. Employee: upload a new file without approval

1. Sign in as `demo.employee` and select the demo project.
2. Open **Documents** and upload `samples/project-brief.txt`.
3. Open its extracted preview. It describes the fictional Atlas portal and says the release milestone is **15 January 2027**.
4. Show version 1. Explain that a new upload is allowed directly, while the backend still checks project membership, file type, extraction, and size.
5. Show indexing status. If AI is unavailable, the retained file and preview still work, but it is clearly marked as not ready for semantic search.

## 3. Employee: request a replacement

1. Open the same document and choose the replacement request action.
2. Select `samples/project-brief-revised.txt` and enter a reason such as “Move the milestone after the revised acceptance-test plan.”
3. Submit the request.
4. Show **Requests** and its pending status.
5. Open the document again: its current content must still show **15 January**, not the proposed **22 January**.

Explain the difference between a proposal and an approved version. Pending file bytes are stored for the reviewer, but they are not visible as the current version and are not allowed into RAG context.

## 4. PM: review and approve

1. Sign in as `demo.pm`.
2. Open **Approvals/Requests** and select the pending request.
3. Read its reason and preview the proposed content.
4. Approve it with a review note.
5. Open the document and show version 2, the retained version 1 history, and the new **22 January 2027** milestone.
6. Return to the employee account and show the outcome notification/status.

Also demonstrate rejection with another request if useful: the PM's rejection should leave the current version unchanged. Explain stale detection: a request records its base version, so it cannot overwrite a later update without being submitted again.

## 5. PM: upload and directly replace a document

The PM can add a project file and directly replace its current version in an assigned active project. A reason is recorded and history is retained. This shows the PM's document capability separately from their responsibility to review employee proposals.

There is no direct PM delete action in this build. The implemented deletion workflow starts with an employee's request on their own upload and ends with PM approval. This is an explicit scope decision in the permission table.

## 6. Employee: deletion request

Use a disposable sample document rather than the file needed for the chat demonstration.

1. Employee uploads the sample.
2. Employee requests deletion with a reason.
3. While pending, the document remains available.
4. PM approves the request.
5. The document becomes soft-deleted and is removed from active listings and allowed RAG sources. Its history and audit record remain.

Explain “soft delete” as “hide the active document and prevent its use, while keeping a historical record of what happened.” It is not a permanent byte-erasure feature.

## 7. Chat: evidence, follow-ups, and isolation

With the sample file indexed:

1. Ask: **“What is the release milestone for the Atlas portal?”**
2. Check the cited file and excerpt. After approval, the current evidence should say **22 January 2027**.
3. Ask a follow-up: **“Who is responsible for the account-recovery screen?”**
4. Open the citation preview and show the source text naming Bilal Ahmed.
5. Ask an unsupported question, such as **“What is the production database password?”**. A responsible answer should say that the evidence does not contain it, not invent a password.
6. Return to the chat list and reopen the conversation to show history persistence.

The model can still make a reasoning or wording mistake. Explain that source references make the answer checkable and the evaluation must score answer correctness and citation correctness. Do not claim that a source-grounded model is automatically perfect.

Chat history is private to the current user. Backend authorization and current SQL source selection are applied before context is sent to the model. Old, deleted, pending, or other-company vectors are not accepted merely because they exist in Chroma.

## 8. Meeting: transcription, correction, approval

Record a short fictional meeting in a supported audio format. Audio uploads must be within 100 MB, no longer than two hours, and have a readable duration. Say, for example:

“We agreed to keep PostgreSQL for Atlas. Bilal will finish the account-recovery screen by the twelfth of January 2027. The support team still needs to approve invoice wording.”

1. Employee or PM uploads the audio in **Meetings** with a title.
2. Start processing. Show the processing state, then the transcript and extracted decisions/tasks.
3. Sign in as PM, correct any transcription error, and review the owner and due-date fields.
4. Approve the meeting knowledge.
5. Ask a project-chat question about the approved meeting and open the meeting reference.

The transcript preserves time markers from audio segments. Those help a reviewer locate supporting speech; they do not guarantee speaker identification. The system does not analyse video or identify speakers automatically. Only the approved meeting content is searchable knowledge.

## 9. Handover summary

1. As PM, open **Handover summaries**.
2. Create a manual draft, or generate a draft after AI is ready.
3. Review its content and citations. Edit the draft so it accurately describes the project.
4. Publish it.
5. As employee, show the published summary and notification. Unpublished PM drafts should not appear in the employee list.

The summary is a human-reviewed handover artifact. A generated draft is not published automatically.

## Questions you should be able to answer

| Question | Clear explanation |
| --- | --- |
| Why PostgreSQL and Chroma? | PostgreSQL stores structured facts and permissions; Chroma helps find relevant text by meaning. |
| What is an embedding? | A numerical representation of text used to compare how related two pieces of text are. |
| What is RAG? | Retrieve relevant allowed source text, then ask the model to answer using that text. |
| Why preserve versions? | So a change does not erase the earlier document and its reason; only the current version answers new questions. |
| Why PM approval? | It prevents an employee's proposed replacement or deletion from immediately changing shared project knowledge. |
| What if AI is offline? | Core document and approval functions remain available; AI functions show a clear error and can be retried after preparation. |
| What makes it local? | The supplied setup stores data on the machine and calls local Ollama, local embeddings, and local Whisper. |
| Is a 10-second answer guaranteed? | No. It is a target to measure on the stated hardware with a defined test set. |

## Record your own evaluation results

Measure with the actual machine you will demonstrate. Record CPU/RAM, model names, file count, whether models were warm, and a fixed question set. Record retrieval correctness, answer correctness, citation correctness, latency, and whether permission tests were denied. Keep failures in the results and explain what was changed. The included code checks do not replace this model-quality evaluation.
