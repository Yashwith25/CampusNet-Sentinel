"""Exact, idempotent usage accounting.

RADIUS reports CUMULATIVE counters, not increments. This service converts them
to increments without double counting:
  first update      -> delta = counter (session counters start at zero)
  normal update     -> delta = counter - last counter
  duplicate update  -> ignored (delta 0)
  older timestamp   -> ignored (out of order)
  counter decreased -> treated as a reset: new baseline, counted from zero
Gigawords are folded in:  full = giga * 2**32 + octets
(A restarted session should arrive with a NEW Acct-Session-Id; the reset rule
covers a counter that drops under the same ID.)
"""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.session import NetSession
from app.models.usage import UsageCounter

TWO32 = 1 << 32


def full_counter(octets: int, giga: int = 0) -> int:
    if octets < 0 or giga < 0:
        raise ValueError("counters cannot be negative")
    return giga * TWO32 + octets


class UnknownSession(KeyError):
    pass


@dataclass(frozen=True)
class UpdateResult:
    outcome: str       # first | normal | reset | duplicate | out_of_order
    delta_in: int
    delta_out: int


def period_bounds(now_utc: datetime, period: str, tz_name: str) -> tuple[datetime, datetime, str]:
    """Return (start_utc, end_utc, key) of the period containing now_utc.
    Boundaries are local midnight in tz_name, converted to naive UTC."""
    tz = ZoneInfo(tz_name)
    local = now_utc.replace(tzinfo=timezone.utc).astimezone(tz)
    if period == "daily":
        start_d = local.date()
        end_d = start_d + timedelta(days=1)
        key = start_d.isoformat()
    elif period == "monthly":
        start_d = local.date().replace(day=1)
        end_d = date(start_d.year + (start_d.month == 12), start_d.month % 12 + 1, 1)
        key = f"{start_d.year:04d}-{start_d.month:02d}"
    else:
        raise ValueError(f"unknown period {period!r}")

    def to_utc(d: date) -> datetime:
        return (datetime.combine(d, time.min, tzinfo=tz)
                .astimezone(timezone.utc).replace(tzinfo=None))

    return to_utc(start_d), to_utc(end_d), key


class AccountingService:
    def __init__(self, db: Session):
        self.db = db

    def start_session(self, user_id: int, acct_session_id: str, ip: str | None,
                      started_at: datetime, access_method: str = "wifi") -> NetSession:
        existing = self.db.scalars(
            select(NetSession).where(NetSession.session_id == acct_session_id)).first()
        if existing:
            return existing
        sess = NetSession(session_id=acct_session_id, user_id=user_id, ip=ip,
                          started_at=started_at, access_method=access_method)
        self.db.add(sess)
        self.db.flush()
        return sess

    def end_session(self, acct_session_id: str, ended_at: datetime) -> None:
        sess = self._get(acct_session_id)
        sess.ended_at, sess.status = ended_at, "ended"
        self.db.flush()

    def _get(self, acct_session_id: str) -> NetSession:
        sess = self.db.scalars(
            select(NetSession).where(NetSession.session_id == acct_session_id)).first()
        if sess is None:
            raise UnknownSession(acct_session_id)
        return sess

    def record_update(self, acct_session_id: str, in_octets: int, out_octets: int,
                      at: datetime, in_giga: int = 0, out_giga: int = 0) -> UpdateResult:
        sess = self._get(acct_session_id)
        cur_in = full_counter(in_octets, in_giga)
        cur_out = full_counter(out_octets, out_giga)

        last = self.db.scalars(
            select(UsageCounter).where(UsageCounter.session_id == sess.id)
            .order_by(UsageCounter.recorded_at.desc(), UsageCounter.id.desc()).limit(1)).first()

        if last is None:
            outcome, d_in, d_out = "first", cur_in, cur_out
        elif at < last.recorded_at:
            return UpdateResult("out_of_order", 0, 0)
        elif cur_in < last.raw_in or cur_out < last.raw_out:
            outcome, d_in, d_out = "reset", cur_in, cur_out
        else:
            d_in, d_out = cur_in - last.raw_in, cur_out - last.raw_out
            if d_in == 0 and d_out == 0:
                return UpdateResult("duplicate", 0, 0)
            outcome = "normal"

        self.db.add(UsageCounter(
            session_id=sess.id, recorded_at=at, raw_in=cur_in, raw_out=cur_out,
            delta_in=d_in, delta_out=d_out, outcome=outcome,
            input_octets=in_octets, output_octets=out_octets,
            input_gigawords=in_giga, output_gigawords=out_giga,
            total_bytes=cur_in + cur_out))
        self.db.flush()
        return UpdateResult(outcome, d_in, d_out)

    def usage_total(self, user_id: int, start_utc: datetime, end_utc: datetime,
                    count_upload: bool = True, count_download: bool = True) -> int:
        """Bytes in [start, end). 'in' = from the client = upload; 'out' = download."""
        row = self.db.execute(
            select(func.coalesce(func.sum(UsageCounter.delta_in), 0),
                   func.coalesce(func.sum(UsageCounter.delta_out), 0))
            .join(NetSession, NetSession.id == UsageCounter.session_id)
            .where(NetSession.user_id == user_id,
                   UsageCounter.recorded_at >= start_utc,
                   UsageCounter.recorded_at < end_utc)).one()
        up, down = int(row[0]), int(row[1])
        return (up if count_upload else 0) + (down if count_download else 0)
