# Investigation workflow

The worker loads the authorized case, reconciles INR amounts, obtains competing hypotheses, checks scoped KFS clauses, identifies an evidence gap and proposes a next step. The only model-callable function is inspect. Its arguments must reference allowlisted hypotheses and facts in the active comparison. Invalid model output is discarded. The worker can continue with labeled deterministic routing. No ledger or approval capability is passed to the model.

The six-node LangGraph interrupts before resolution. The worker stores the latest serialized checkpoint with the case. A confirmed response queues a resume for the same run. The worker reopens the case under lock and checks tenant, case, snapshot and outstanding question before resolution. A material correction starts a new investigation. The planner runs after reconciliation and after confirmed replies. A nested LangGraph interprets the reply, identifies affected findings, constructs permitted requests, selects a step, checks source locators and records the decision. Automatic questioning is capped at three requests per run. A reviewer can separately request one clarification.

| Evidence | Next step |
|---|---|
| Signed authorization offered | Ask for the approved record if no attachment was provided |
| Consent denied | Assign lender evidence collection to an analyst |
| Charge unclear | Explain the cited premium and ask once about consent |
| Rate, tenure or instalment conflict | Group the issues into one terms request |
| Unexplained residual or different reported credit | Ask for a receipt |
| Unsupported or unresolved meaning | Leave the issue for staff review |

The existing Sarvam inspection may select among supported initial requests in live mode. Replanning uses bounded English and Hindi patterns and the stored evidence. It sends no borrower testimony to a second model. Unsupported phrasing may require manual review. Interpretations cannot establish consent, adjust amounts or authorize operations. Internal requests are staff assignments in the case. No external lender is contacted.

Set PLANNER_MODE to active, shadow or off for new investigations. Shadow records proposed decisions alongside legacy routing without issuing extra requests. Off uses the legacy route. Existing runs retain their selected mode. Keep compatible workers running through completion and retain schema 008. V2_SHADOW controls the independent evidence projection.

A decision binds the proposal digest, policy version, reviewer, snapshot, operation key and expiry. At admission and dispatch the worker checks the immutable approval again. A simulated lost response persists an unknown outcome. Verification runs in a later transaction and reads by operation key. Delayed reads get up to three attempts. Incorrect results block closure and further writes.

## Finding resolution

The analyst specifies an INR fee allocation. The server checks the extracted fee comparison, available balance, source release and original receipt. Only the supported processing fee variance is eligible. A reviewer approves the immutable proposal, including the snapshot, allocation, original transaction history and expiry. The worker reserves that amount before dispatch.

A successful read-back requires the original receipt, each earlier credit unchanged, one new operation and the exact expected cumulative amount. A lost response triggers lookup under the same operation key. Exceptions freeze further allocation. Neither a proposed amount nor a delivered review task counts as a credit.

The reviewer records a decision against each material finding and cites the current comparison facts. A schedule discrepancy may warrant a documented no-action decision. A matched replacement can support resolution by new evidence. An open escalation keeps the case open. A verified fee correction leaves an unresolved insurance finding in Review.

## Durable waits and recovery

A checkpoint carries tenant, case, run, input snapshot, cursor, accepted job reference, graph version and serializer version. The worker can still read the earlier two-element encoding. An incompatible envelope stops the job for staff review. Keep the confirmed reply when retrying. Restore a compatible worker before retrying an incompatible checkpoint.

The demo schedules an audit reminder after three days and reviewer escalation after four. These are product defaults, independent of regulatory dates. Replies and replacements retire their own clocks. Replacing an agreement preserves a lender request about the unchanged premium. Expiry never supplies consent or approves a credit. Reminders are audit events and escalations appear in the case. No email or SMS is sent.

The worker normally claims one job at a time. Across workers, `TENANT_CONCURRENCY` defaults to two. A due verification gets a 60-second ordering advantage. A 60-second lease renews every 20 seconds within a 240-second operation window that reserves 15 seconds for finalization. A separate five-second process pulse continues during I/O. A stalled loop exits for supervisor recovery. The planner defaults to eight iterations and 25 calls per cycle.

### Operator recovery

1. Inspect the job ID and trace in worker logs. An HTTP 402 creates a critical log and pauses new worker calls for that tenant. An affected case shows a recoverable failure. Voice and other tenants sharing the same provider account need separate operator attention.
2. Resolve provider billing before resuming. With an authorized database operator, identify the tenant from the failed job and clear only its `tenant_dispatch.billing` value from `paused` to SQL NULL. Use the existing analyst retry for the affected documents or investigation. A retry retains any saved document reference.
3. If an interrupted paid call has no accepted output, inspect provider history and charges before retrying. The system cannot prove whether that call was billed. A transport retry for document submission retains the original operation key. Provider deduplication is unverified.
4. For an unknown sandbox outcome, look up and verify the existing operation. Never create a second action to clear an uncertain state.
