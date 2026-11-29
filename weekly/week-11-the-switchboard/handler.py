
import json
import re
import unicodedata
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover
    ZoneInfo = None

UTC = timezone.utc
_ISOZ = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")
_COMPACT = re.compile(r"(\d{2}|\d{4})(\d\d)(\d\d)(\d\d)(\d\d)(\d\d)([+-]\d{4}|Z)?")
_DIGITS = re.compile(r"\d+")
_FASTPHONE = re.compile(r"\+[1-9]\d{7,14}")
_EXT = re.compile(r"\s*(?:x|ext\.?|extension)\s*\d+$", re.I)
_NULLWORDS = frozenset((
    "", "anonymous", "restricted", "unknown", "unavailable", "private",
    "withheld", "null", "none", "n/a", "na", "nan",
))
_ABSENT_STR = frozenset(("", "null", "none", "0", "nan", "n/a"))

_CITY_ZONE = {
    "stl": "America/Chicago", "chi": "America/Chicago", "dal": "America/Chicago",
    "hou": "America/Chicago", "msp": "America/Chicago", "kc": "America/Chicago",
    "mem": "America/Chicago", "nola": "America/Chicago", "okc": "America/Chicago",
    "aus": "America/Chicago", "sat": "America/Chicago", "mke": "America/Chicago",
    "den": "America/Denver", "slc": "America/Denver", "abq": "America/Denver",
    "phx": "America/Phoenix", "tus": "America/Phoenix",
    "nyc": "America/New_York", "bos": "America/New_York", "atl": "America/New_York",
    "phl": "America/New_York", "dca": "America/New_York", "mia": "America/New_York",
    "det": "America/New_York", "clt": "America/New_York", "tpa": "America/New_York",
    "orl": "America/New_York", "pit": "America/New_York", "bal": "America/New_York",
    "lax": "America/Los_Angeles", "sfo": "America/Los_Angeles",
    "sea": "America/Los_Angeles", "sd": "America/Los_Angeles",
    "san": "America/Los_Angeles", "pdx": "America/Los_Angeles",
    "las": "America/Los_Angeles", "sjc": "America/Los_Angeles",
}
_ZCACHE = {}

_CAUSE_NAMES = {
    "USER_BUSY": 17, "NORMAL_CLEARING": 16, "NO_USER_RESPONDING": 18,
    "NO_ANSWER": 19, "NO_ANSWER_FROM_USER": 19, "BUSY": 17,
}

_EPOCH_MIN = 31536000.0  # anything before 1971 is a sentinel, not a real time


def _zone_for(switch):
    if not isinstance(switch, str):
        return None
    parts = switch.lower().split("-")
    if len(parts) < 2:
        return None
    name = _CITY_ZONE.get(parts[1])
    if name is None or ZoneInfo is None:
        return None
    z = _ZCACHE.get(name)
    if z is None:
        try:
            z = ZoneInfo(name)
        except Exception:
            return None
        _ZCACHE[name] = z
    return z


def _default_tz(switch):
    if isinstance(switch, str) and switch.lower().startswith("sbc"):
        return UTC
    return _zone_for(switch)


def parse_time(v, switch):
    """-> (present, epoch). present False: absent. epoch None: present but unusable."""
    if v is None:
        return False, None
    t = type(v)
    if t is str:
        s = v.strip()
        if s.lower() in _ABSENT_STR:
            return False, None
        if _ISOZ.fullmatch(s):
            try:
                return True, datetime.fromisoformat(s).timestamp()
            except ValueError:
                return True, None
        m = _COMPACT.fullmatch(s)
        if m is not None and len(s) >= 12:
            yy, mo, d, h, mi, sec, off = m.groups()
            y = int(yy)
            if len(yy) == 2:
                y += 2000
            if off is None:
                tz = _default_tz(switch)
            elif off == "Z":
                tz = UTC
            else:
                sign = -1 if off[0] == "-" else 1
                tz = timezone(sign * timedelta(hours=int(off[1:3]), minutes=int(off[3:5])))
            if tz is None:
                return True, None
            try:
                return True, datetime(y, int(mo), int(d), int(h), int(mi), int(sec), tzinfo=tz).timestamp()
            except ValueError:
                return True, None
        if s.isdigit() and len(s) in (10, 13):
            n = float(s)
            return _num(n)
        if "T" in s or " " in s:
            try:
                dt = datetime.fromisoformat(s)
            except ValueError:
                return True, None
            if dt.tzinfo is None:
                tz = _default_tz(switch)
                if tz is None:
                    return True, None
                dt = dt.replace(tzinfo=tz)
            return True, dt.timestamp()
        return True, None
    if t is int or t is float:
        return _num(float(v))
    return True, None


def _num(n):
    if n != n or n <= 0:
        return False, None
    if n > 1e11:
        n /= 1000.0
    return True, n


def fmt_utc(ep):
    return datetime.fromtimestamp(int(ep // 1), UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _nanp_ok(d10):
    return d10[0] in "23456789" and d10[3] in "23456789"


def norm_phone(v):
    t = type(v)
    if t is str:
        s = v
    elif t is int:
        s = str(v)
    elif t is float:
        if v != v or not v.is_integer():
            return None
        s = str(int(v))
    elif t is dict:
        s = None
        for k in ("number", "e164", "value", "digits", "msisdn"):
            x = v.get(k)
            if isinstance(x, (str, int)) and not isinstance(x, bool):
                s = str(x)
                break
        if s is None:
            return None
    else:
        return None
    if _FASTPHONE.fullmatch(s):
        if s[1] == "1" and len(s) != 12:
            return None
        return s
    if not s.isascii():
        s = unicodedata.normalize("NFKC", s)
    s = s.strip()
    low = s.lower()
    if low in _NULLWORDS:
        return None
    for p in ("sips:", "sip:", "tel:"):
        if low.startswith(p):
            s = s[len(p):]
            low = s.lower()
            break
    for ch in ("@", ";"):
        i = s.find(ch)
        if i >= 0:
            s = s[:i]
    s = s.strip()
    s = _EXT.sub("", s)
    s = s.replace("(0)", "")
    if s.startswith("*"):
        s = re.sub(r"^\*(?:67|82|31#)", "", s)
    s = s.strip()
    for c in s:
        if c.isalpha():
            return None
    plus = s.startswith("+")
    digits = "".join(c for c in s if c.isdigit())
    if not digits.isascii():
        return None
    if not digits:
        return None
    n = len(digits)
    if plus:
        if digits.startswith("00"):
            digits = digits[2:]
            n = len(digits)
        if n < 8 or n > 15 or digits[0] == "0":
            return None
        if digits[0] == "1" and n != 11:
            return None
        return "+" + digits
    if digits.startswith("011") and n > 11:
        digits = digits[3:]
        n = len(digits)
        if n < 8 or n > 15 or digits[0] == "0":
            return None
        return "+" + digits
    if digits.startswith("00"):
        digits = digits[2:]
        n = len(digits)
        if n < 8 or n > 15 or digits[0] == "0":
            return None
        return "+" + digits
    if n == 11 and digits[0] == "1":
        return "+" + digits
    if n == 10:
        if _nanp_ok(digits):
            return "+1" + digits
        return None
    if 8 <= n <= 15 and digits[0] != "0":
        return "+" + digits
    return None


def _cause(v):
    t = type(v)
    if t is int:
        return v
    if t is float:
        return int(v) if v == v and v.is_integer() else None
    if t is str:
        s = v.strip()
        try:
            return int(s)
        except ValueError:
            pass
        try:
            f = float(s)
            return int(f) if f.is_integer() else None
        except ValueError:
            return _CAUSE_NAMES.get(s.upper().replace(" ", "_"))
    return None


def _outcome(connected, cause):
    if connected:
        return "completed"
    if cause == 17:
        return "busy"
    if cause == 16 or cause == 18 or cause == 19:
        return "missed"
    return "failed"


def _g(rec, names):
    for n in names:
        x = rec.get(n)
        if x is not None:
            return x
    return None


class Handler:
    def __init__(self):
        self.seen = set()
        self.held = {}

    def process(self, raw):
        try:
            return self._process(raw)
        except Exception:
            return []

    def _process(self, raw):
        try:
            rec = json.loads(raw)
        except (ValueError, TypeError):
            return []
        if type(rec) is not dict:
            return []
        rt = rec.get("record_type")
        if rt is None:
            for k in ("record", "data", "cdr", "payload"):
                inner = rec.get(k)
                if type(inner) is dict and "call_id" in inner:
                    rec = inner
                    rt = rec.get("record_type")
                    break
        if type(rt) is not str or rt.strip().upper() != "MOC":
            return []
        cid = rec.get("call_id")
        tc = type(cid)
        if tc is int:
            cid = str(cid)
        elif tc is not str or cid == "":
            return []

        switch = rec.get("switch")
        is_new = isinstance(switch, str) and switch.lower().startswith("sbc")

        held = self.held.get(cid)
        if held is None and cid in self.seen:
            return []

        cp, cep = parse_time(_g(rec, ("connect_time", "answer_time")), switch)
        if cp and cep is not None and cep < _EPOCH_MIN:
            cp, cep = False, None
        rp, rep = parse_time(_g(rec, ("release_time", "end_time", "disconnect_time")), switch)
        if rep is not None and rep < _EPOCH_MIN:
            rep = None
        cause = _cause(_g(rec, ("cause", "cause_code", "release_cause")))
        caller = norm_phone(_g(rec, ("caller", "calling_number", "a_number")))
        callee = norm_phone(_g(rec, ("callee", "called_number", "b_number")))

        if held is not None:
            if cep is not None and (held[0] is None or cep < held[0]):
                held[0] = cep
            if rep is not None and (held[1] is None or rep >= held[1]):
                held[1] = rep
                held[2] = cause
            if held[3] is None:
                held[3] = caller
            if held[4] is None:
                held[4] = callee
            if cp:
                held[5] = True
            return []

        if is_new:
            self.seen.add(cid)
            return [self._row(cid, caller, callee, cp, cep, rep, cause)]
        self.held[cid] = [cep, rep, cause, caller, callee, cp]
        return []

    @staticmethod
    def _row(cid, caller, callee, connected, cep, rep, cause):
        if connected:
            if cep is None:
                at = None
                talk = None
            else:
                at = fmt_utc(cep)
                if rep is None or rep < cep:
                    talk = None
                else:
                    talk = int(rep - cep)
        else:
            at = None
            talk = 0
        return {
            "call_id": cid,
            "caller": caller,
            "callee": callee,
            "connected_at": at,
            "talk_s": talk,
            "outcome": _outcome(connected, cause),
        }

    def finalize(self):
        out = []
        try:
            for cid, h in self.held.items():
                try:
                    out.append(self._row(cid, h[3], h[4], h[5], h[0], h[1], h[2]))
                except Exception:
                    continue
        except Exception:
            pass
        self.held = {}
        return out
