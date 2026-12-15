# Hold rules

Apply the first matching rule and stop.

- If the stock is neither plain nor foil, or the quantity is missing, return NEED-SPEC.
- If the proof is not approved, return WAIT-PROOF. This includes missing proof status.
- Approved foil orders above 400 copies require REVIEW before scheduling.
- All other orders can be scheduled.
