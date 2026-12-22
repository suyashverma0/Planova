from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


@dataclass(frozen=True)
class AvailabilityRule:
    """Normalized availability rule (recurring weekday window or specific-date slot)."""

    day_of_week: int | None
    specific_date: date | None
    start_time: time
    end_time: time
    is_recurring: bool
    is_blocked: bool


@dataclass(frozen=True)
class LockedBlock:
    """Existing locked schedule item in UTC that the solver must avoid."""

    start_utc: datetime
    end_utc: datetime


@dataclass(frozen=True)
class TimeWindow:
    """Contiguous free interval in minutes relative to horizon_start_utc."""

    start_minute: int
    end_minute: int
    day_index: int


@dataclass(frozen=True)
class HorizonGrid:
    """Expanded planning horizon with free windows, blocker intervals, and local day bounds."""

    horizon_start_utc: datetime
    horizon_end_utc: datetime
    horizon_minutes: int
    timezone_name: str
    free_windows: list[TimeWindow]
    blocker_intervals: list[tuple[int, int]]
    day_minute_ranges: list[tuple[int, int]]


def _merge_intervals(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]:
    if not intervals:
        return []
    sorted_iv = sorted(intervals, key=lambda x: (x[0], x[1]))
    merged: list[tuple[int, int]] = [sorted_iv[0]]
    for start, end in sorted_iv[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end:
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))
    return merged


def _subtract_intervals(
    available: list[tuple[int, int]],
    blocked: list[tuple[int, int]],
) -> list[tuple[int, int]]:
    if not available:
        return []
    if not blocked:
        return _merge_intervals(available)

    result = _merge_intervals(available)
    for b_start, b_end in _merge_intervals(blocked):
        next_result: list[tuple[int, int]] = []
        for a_start, a_end in result:
            if b_end <= a_start or b_start >= a_end:
                next_result.append((a_start, a_end))
            else:
                if a_start < b_start:
                    next_result.append((a_start, b_start))
                if b_end < a_end:
                    next_result.append((b_end, a_end))
        result = next_result
    return result


def build_horizon_grid(
    availabilities: list[AvailabilityRule],
    horizon_start_date: date,
    horizon_days: int,
    timezone_name: str = "UTC",
    locked_blocks: list[LockedBlock] | None = None,
) -> HorizonGrid:
    """Expand user availability rules into discrete minute windows over the planning horizon."""
    if horizon_days < 1:
        raise ValueError("horizon_days must be at least 1")

    try:
        tz = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Invalid timezone: {timezone_name}") from exc

    horizon_start_local = datetime.combine(horizon_start_date, time.min, tzinfo=tz)
    horizon_end_local = datetime.combine(horizon_start_date + timedelta(days=horizon_days), time.min, tzinfo=tz)
    horizon_start_utc = horizon_start_local.astimezone(UTC)
    horizon_end_utc = horizon_end_local.astimezone(UTC)
    horizon_minutes = int((horizon_end_utc - horizon_start_utc).total_seconds() // 60)

    def to_minute(dt_utc: datetime) -> int:
        return int((dt_utc - horizon_start_utc).total_seconds() // 60)

    locked_minutes: list[tuple[int, int]] = []
    for block in locked_blocks or []:
        s = max(0, to_minute(block.start_utc.astimezone(UTC)))
        e = min(horizon_minutes, to_minute(block.end_utc.astimezone(UTC)))
        if s < e:
            locked_minutes.append((s, e))

    free_windows: list[TimeWindow] = []
    day_minute_ranges: list[tuple[int, int]] = []

    for day_idx in range(horizon_days):
        current_date = horizon_start_date + timedelta(days=day_idx)
        weekday = current_date.weekday()

        day_start_utc = datetime.combine(current_date, time.min, tzinfo=tz).astimezone(UTC)
        day_end_utc = datetime.combine(current_date + timedelta(days=1), time.min, tzinfo=tz).astimezone(UTC)
        day_minute_ranges.append((to_minute(day_start_utc), to_minute(day_end_utc)))

        day_avail: list[tuple[int, int]] = []
        day_blocked: list[tuple[int, int]] = list(locked_minutes)

        for rule in availabilities:
            matches = (
                (rule.is_recurring and rule.day_of_week == weekday)
                or (not rule.is_recurring and rule.specific_date == current_date)
            )
            if not matches:
                continue

            start_utc = datetime.combine(current_date, rule.start_time, tzinfo=tz).astimezone(UTC)
            end_utc = datetime.combine(current_date, rule.end_time, tzinfo=tz).astimezone(UTC)
            iv = (max(0, to_minute(start_utc)), min(horizon_minutes, to_minute(end_utc)))
            if iv[0] >= iv[1]:
                continue

            if rule.is_blocked:
                day_blocked.append(iv)
            else:
                day_avail.append(iv)

        for free_start, free_end in _subtract_intervals(day_avail, day_blocked):
            free_windows.append(
                TimeWindow(start_minute=free_start, end_minute=free_end, day_index=day_idx)
            )

    free_pairs = _merge_intervals([(w.start_minute, w.end_minute) for w in free_windows])
    blocker_intervals: list[tuple[int, int]] = []
    cursor = 0
    for f_start, f_end in free_pairs:
        if cursor < f_start:
            blocker_intervals.append((cursor, f_start))
        cursor = max(cursor, f_end)
    if cursor < horizon_minutes:
        blocker_intervals.append((cursor, horizon_minutes))

    return HorizonGrid(
        horizon_start_utc=horizon_start_utc,
        horizon_end_utc=horizon_end_utc,
        horizon_minutes=horizon_minutes,
        timezone_name=timezone_name,
        free_windows=free_windows,
        blocker_intervals=blocker_intervals,
        day_minute_ranges=day_minute_ranges,
    )


def date_to_horizon_bounds(
    start_date: date | None,
    due_date: date | None,
    grid: HorizonGrid,
) -> tuple[int, int]:
    """Convert optional task start_date and due_date into clamped horizon minute bounds."""
    tz = ZoneInfo(grid.timezone_name)
    earliest = 0
    latest = grid.horizon_minutes

    if start_date is not None:
        start_utc = datetime.combine(start_date, time.min, tzinfo=tz).astimezone(UTC)
        earliest = max(0, int((start_utc - grid.horizon_start_utc).total_seconds() // 60))

    if due_date is not None:
        end_utc = datetime.combine(due_date + timedelta(days=1), time.min, tzinfo=tz).astimezone(UTC)
        latest = min(grid.horizon_minutes, int((end_utc - grid.horizon_start_utc).total_seconds() // 60))

    return earliest, latest
