"""Read-side validation of a single staff member's half-open shifts."""


def partition(shifts):
    ordered = sorted(shifts, key=lambda s: (s.starts_at, s.ends_at))
    invalid = set()
    longest = None
    for i, shift in enumerate(ordered):
        span = (shift.ends_at - shift.starts_at).total_seconds()
        if span <= 0 or not 0 <= shift.available_minutes * 60 <= span:
            invalid.add(i)
        if longest is not None and shift.starts_at < ordered[longest].ends_at:
            invalid.update((longest, i))
        if longest is None or shift.ends_at > ordered[longest].ends_at:
            longest = i
    return ([s for i, s in enumerate(ordered) if i not in invalid],
            [s for i, s in enumerate(ordered) if i in invalid])

