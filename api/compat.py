"""
ABO/Rh blood compatibility table.
compatible_donor_types(recipient_bg) -> set of donor blood groups that can donate to recipient.
"""

_COMPAT = {
    'O+': {'O+', 'O-'},
    'O-': {'O-'},
    'A+': {'A+', 'A-', 'O+', 'O-'},
    'A-': {'A-', 'O-'},
    'B+': {'B+', 'B-', 'O+', 'O-'},
    'B-': {'B-', 'O-'},
    'AB+': {'A+', 'A-', 'B+', 'B-', 'O+', 'O-', 'AB+', 'AB-'},
    'AB-': {'A-', 'B-', 'O-', 'AB-'},
}


def compatible_donor_types(recipient_bg: str) -> set:
    return _COMPAT.get(recipient_bg, set())
