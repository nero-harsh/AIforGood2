"""Cost ledger: aggregates LLM cost events into a summary for the cockpit."""


def get_ledger(store) -> dict:
    total        = store.get_cost_total()
    llm_calls    = store.get_llm_call_count()
    all_msgs     = store.get_message_count()
    llm_msgs     = store.get_llm_message_count()
    all_needs    = store.list_needs()
    closed       = [n for n in all_needs if n['state'] == 'CLOSED_LOGGED']
    active       = [n for n in all_needs if n['state'] not in ('CLOSED_LOGGED', 'FAILED')]

    cost_per_conv = round(total / max(len(closed), 1), 6)
    pct_no_llm    = round((1 - llm_msgs / max(all_msgs, 1)) * 100, 1)
    pct_no_llm    = max(0.0, min(99.9, pct_no_llm))

    # Illustrative: 10k donors, 10% need monthly coordination
    national_proj = round(cost_per_conv * 10_000 * 0.10, 2)

    return {
        'total_cost_usd':              round(total, 6),
        'llm_calls':                   llm_calls,
        'total_messages':              all_msgs,
        'llm_messages':                llm_msgs,
        'pct_handled_without_llm':     pct_no_llm,
        'cost_per_conversation_usd':   cost_per_conv,
        'active_needs':                len(active),
        'closed_needs':                len(closed),
        'national_projection_usd':     national_proj,
        'national_projection_note':    (
            '[Illustrative] 10k donors × 10% monthly need × cost/conversation. '
            'Stated assumption, not a measurement.'
        ),
        'budget_headroom_usd':         round(max(0.0, 40.0 - total), 2),
        'recent_events':               store.get_cost_events(limit=10),
    }
