"""Append-only audit log — thin wrapper over store.log_audit."""


def log_event(store, actor: str, action: str, need_id: str = None,
              donor_id: str = None, reason: str = None,
              pii_accessed: bool = False, cost_usd: float = 0.0) -> None:
    store.log_audit(actor, action, need_id=need_id, donor_id=donor_id,
                    reason=reason, pii_accessed=pii_accessed, cost_usd=cost_usd)
