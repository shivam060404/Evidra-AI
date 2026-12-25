# Investigation workflow

The worker loads the authorized case, reconciles INR amounts, obtains competing hypotheses, checks scoped KFS clauses, identifies an evidence gap and proposes a next step. The only model-callable function is inspect. Its arguments must reference allowlisted hypotheses and facts in the active comparison. Invalid arguments fail the job. No ledger or approval capability is passed to the model.

The six-node LangGraph interrupts before resolution. The worker stores the latest serialized checkpoint with the case. A confirmed response queues a resume for the same run. The worker reopens the case under lock and checks tenant, case, snapshot and outstanding question before resolution. A material correction starts a new investigation. The demo makes one reasoning pass with one question per outstanding dispute. There is no open-ended retry loop for questioning.

A decision binds the proposal digest, policy version, reviewer, snapshot, operation key and expiry. At admission and dispatch the worker checks the immutable approval again. A simulated lost response persists an unknown outcome. Verification runs in a later transaction and reads by operation key. Delayed reads get up to three attempts. Incorrect results block closure and further writes.
