"""The seeded task order the check-pays runner used (predictions/check-pays.md, "Case set").

``--limit N`` and the ceiling rule take a prefix of this order; check_check_pays.py imports it to replay them.
"""

import hashlib

ORDER_SALT = "check-pays-v1:"


def task_order(task_ids: list[str]) -> list[str]:
    """Seeded interleaved order; ``--limit N`` takes a prefix of it."""
    return sorted(task_ids, key=lambda t: hashlib.sha256(f"{ORDER_SALT}{t}".encode()).hexdigest())
