import json
import re
from collections import deque
from datetime import datetime, timedelta
from decimal import Decimal

try:
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover
    ZoneInfo = None

# ----------------------------------------------------------------- constants

_HEX16 = re.compile(r"[0-9a-f]{16}").fullmatch
_HEX32 = re.compile(r"[0-9a-f]{32}").fullmatch
_ISHEX = re.compile(r"[0-9a-fA-F]+").fullmatch
_ZERO16 = "0" * 16
_ZERO32 = "0" * 32

_B64 = {c: i for i, c in enumerate(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/")}
_B64["-"] = 62
_B64["_"] = 63

_KIND_INT = {0: "INTERNAL", 1: "INTERNAL", 2: "SERVER", 3: "CLIENT",
             4: "PRODUCER", 5: "CONSUMER"}
_KIND_STR = {"": "INTERNAL", "UNSPECIFIED": "INTERNAL", "INTERNAL": "INTERNAL",
             "SERVER": "SERVER", "CLIENT": "CLIENT", "PRODUCER": "PRODUCER",
             "CONSUMER": "CONSUMER", "0": "INTERNAL", "1": "INTERNAL",
             "2": "SERVER", "3": "CLIENT", "4": "PRODUCER", "5": "CONSUMER"}

_MULT = {"s": 10 ** 9, "ms": 10 ** 6, "us": 10 ** 3, "ns": 1}
_MIN_SEC = 10 ** 9          # 2001-09-09
_MAX_SEC = 4102444800       # 2100-01-01
_EPOCH = datetime(1970, 1, 1)

_SPAN_KEYS = ("spanId", "spanID", "spanid", "span-id", "id")
_STRICT_SPAN_KEYS = ("span_id", "spanId", "spanID", "spanid", "span-id")
_TRACE_KEYS = ("traceId", "traceID", "traceid", "trace-id", "trace")
_NAME_KEYS = ("operationName", "operation_name", "operation", "span_name")
_KIND_KEYS = ("span_kind", "spanKind", "span.kind")
_SERVICE_KEYS = ("serviceName", "service_name", "service.name", "svc")
_START_KEYS = ("startTime", "start_time_unix_nano", "startTimeUnixNano",
               "start", "timestamp", "start_timestamp", "started_at",
               "start_ts", "startTimeMillis", "startTimeMicros",
               "start_time_ms", "start_time_us", "start_time_ns")
_END_KEYS = ("endTime", "end_time_unix_nano", "endTimeUnixNano", "end",
             "end_timestamp", "ended_at", "end_ts", "finish_time",
             "finishTime", "endTimeMillis", "endTimeMicros", "end_time_ms",
             "end_time_us", "end_time_ns")
_DUR_KEYS = (("duration", None), ("duration_ms", "ms"), ("durationMs", "ms"),
             ("duration_millis", "ms"), ("durationMillis", "ms"),
             ("duration_us", "us"), ("duration_micros", "us"),
             ("durationMicros", "us"), ("duration_ns", "ns"),
             ("duration_nanos", "ns"), ("durationNanos", "ns"),
             ("duration_nano", "ns"), ("duration_s", "s"),
             ("duration_sec", "s"), ("duration_seconds", "s"),
             ("elapsed", None), ("elapsed_ms", "ms"), ("elapsed_us", "us"),
             ("elapsed_ns", "ns"))
_HTTP_KEYS = ("http.response.status_code", "http.status_code", "http.status",
              "http.response.status", "http_status", "http.response_code")
_HEALTH_KEYS = ("http.route", "url.path", "http.target", "http.url",
                "url.full", "http.path", "user_agent.original",
                "http.user_agent")
_ENVELOPE_KEYS = ("spans", "span", "data", "payload", "record", "records",
                  "items", "batch")

# keys that mark a log line or a metric point, never a span
_NOT_SPAN = frozenset((
    "body", "severity", "severity_text", "severityText", "severity_number",
    "severityNumber", "level", "message", "msg", "log", "metric",
    "metric_name", "metricName", "gauge", "histogram", "counter", "sum",
    "data_points", "dataPoints", "value"))
_SIGNAL_KEYS = ("type", "signal", "record_type", "telemetry")

_HEALTH = re.compile(
    r"(?:^|[\s/])_*(?:healthz?|healthy|health[-_ ]?checks?|livez|readyz"
    r"|liveness|readiness)(?:$|[\s/?])"
    r"|^(?:[a-z]+\s+)?/(?:ping|ready|live|alive)/?$"
    r"|grpc\.health\.v1|kube-probe|elb-healthchecker|googlehc",
    re.I).search

_NO_SERVICE = frozenset(("", "null", "none", "nil", "n/a", "na", "unknown",
                         "undefined", "-"))

_ISO = re.compile(
    r"(\d{4})-(\d\d)-(\d\d)[Tt ](\d\d):(\d\d)(?::(\d\d)(?:[.,](\d+))?)?\s*"
    r"(Z|z|UTC|GMT|[+-]\d\d(?::?\d\d)?|[A-Za-z_]+(?:/[A-Za-z_+\-]+)+)?"
).fullmatch
_DURSTR = re.compile(r"([0-9]*\.?[0-9]+)\s*(ns|us|µs|μs|ms|s)", re.I).fullmatch
_HTTPSTR = re.compile(r"\s*(\d{3})(?:\.0+)?(?:\s.*)?").fullmatch
_ERR_WORDS = frozenset(("2", "ERROR", "STATUS_CODE_ERROR", "ERR", "FAILED"))


def _first(rec, keys):
    for k in keys:
        v = rec.get(k)
        if v is not None:
            return v
    return None


# ------------------------------------------------------------------------ ids

def _int_id(n, width):
    if n < 0:
        if n >= -(1 << 63):
            n += 1 << 64
        elif width == 32 and n >= -(1 << 127):
            n += 1 << 128
        else:
            return None
    if n == 0 or n >> (width * 4):
        return None
    return "%0*x" % (width, n)


def _b64_id(s, width):
    s = s.rstrip("=")
    n = len(s)
    if n == 11:
        shift = 2
    elif n == 22 and width == 32:
        shift = 4
    else:
        return None
    acc = 0
    for c in s:
        i = _B64.get(c)
        if i is None:
            return None
        acc = (acc << 6) | i
    return _int_id(acc >> shift, width)


def _u64(x):
    t = type(x)
    if t is str:
        try:
            x = int(x.strip())
        except ValueError:
            try:
                x = int(x.strip(), 16)
            except ValueError:
                return None
    elif t is not int:
        return None
    if x < 0:
        x += 1 << 64
    if x < 0 or x >> 64:
        return None
    return x


def _hex_id(v, width):
    """Any printing of an 8 or 16 byte id -> lowercase hex, or None."""
    t = type(v)
    if t is str:
        s = v.strip()
        if not s:
            return None
        if s[-1] == "=":
            return _b64_id(s, width)
        if s[0] == "-" and s[1:].isdigit():
            return _int_id(int(s), width)
        if s[:2] in ("0x", "0X"):
            s = s[2:]
        if not _ISHEX(s):
            c = s.replace("-", "").replace(":", "").replace(" ", "")
            if not _ISHEX(c):
                return _b64_id(s, width)
            s = c
        n = len(s)
        if s.isdigit() and (17 <= n <= 20 or n > 32):
            r = _int_id(int(s), width)          # decimal printing
            if r is not None or n > width:
                return r
        if n > width:
            return None
        s = s.lower().zfill(width)
        if s == _ZERO16 or s == _ZERO32:
            return None
        return s
    if t is int:
        return _int_id(v, width)
    if t is list:
        n = len(v)
        if n * 2 == width or (width == 32 and n == 8):
            acc = 0
            for b in v:
                if type(b) is not int or not -128 <= b <= 255:
                    return None
                acc = (acc << 8) | (b & 255)
            return _int_id(acc, width)
        return None
    if t is dict:
        lo = _first(v, ("low", "lo"))
        if lo is not None:
            lo = _u64(lo)
            hi = _first(v, ("high", "hi"))
            hi = 0 if hi is None else _u64(hi)
            if lo is None or hi is None:
                return None
            n = (hi << 64) | lo
            if n >> (width * 4):
                return None
            return _int_id(n, width)
        for k in ("hex", "value", "id", "data", "bytes", "base64"):
            x = v.get(k)
            if x is not None and type(x) is not dict:
                return _hex_id(x, width)
    return None


# ---------------------------------------------------------------------- times

def _iso_ns(m):
    try:
        y, mo, d, h, mi, s, frac, tz = m.groups()
        dt = datetime(int(y), int(mo), int(d), int(h), int(mi), int(s or 0))
        off = 0
        if tz and tz not in ("Z", "z", "UTC", "GMT"):
            if tz[0] in "+-":
                digits = tz[1:].replace(":", "")
                off = int(digits[:2]) * 3600 + int(digits[2:4] or 0) * 60
                if tz[0] == "-":
                    off = -off
            else:
                o = dt.replace(tzinfo=ZoneInfo(tz)).utcoffset()
                off = o.days * 86400 + o.seconds
        delta = dt - _EPOCH
        sec = delta.days * 86400 + delta.seconds - off
        return sec * 10 ** 9 + (int((frac + "00000000")[:9]) if frac else 0)
    except Exception:
        return None


def _time_ns(v, unit):
    """-> (nanoseconds, unit) or None. unit None: read it off the size."""
    t = type(v)
    if t is int:
        n = v
    elif t is str:
        s = v.strip()
        if s.isdigit():
            try:
                n = int(s)
            except ValueError:
                return None
        else:
            m = _ISO(s)
            if m:
                ns = _iso_ns(m)
                return None if ns is None else (ns, "iso")
            try:
                n = Decimal(s)
            except Exception:
                return None
            if not n.is_finite():
                return None
    elif t is Decimal:
        n = v
        if not n.is_finite():
            return None
    else:
        return None
    if n <= 0:
        return None
    if unit is None or unit == "iso":
        unit = ("s" if n < 1e11 else "ms" if n < 1e14
                else "us" if n < 1e17 else "ns")
    ns = n * _MULT[unit]
    if type(ns) is not int:
        ns = int(ns)
    return ns, unit


def _dur_ns(v, unit):
    t = type(v)
    if t is int:
        n = v
    elif t is Decimal:
        n = v
    elif t is str:
        s = v.strip()
        m = _DURSTR(s)
        try:
            if m:
                n = Decimal(m.group(1))
                unit = m.group(2).lower()
                if unit not in _MULT:
                    unit = "us"
            else:
                n = Decimal(s)
        except Exception:
            return None
    else:
        return None
    mult = _MULT.get(unit)
    if mult is None:
        return None
    if t is not int and not n.is_finite():
        return None
    if n < 0:
        return None
    return int(n * mult)


# ------------------------------------------------------------- small cleaners

def _kind(v):
    t = type(v)
    if t is int:
        return _KIND_INT.get(v)
    if v is None:
        return "INTERNAL"
    if t is str:
        s = v.strip().upper()
        if s.startswith("SPAN_KIND_"):
            s = s[10:]
        return _KIND_STR.get(s)
    if t is Decimal and v.is_finite() and v == v.to_integral_value():
        return _KIND_INT.get(int(v))
    return None


def _http(v):
    t = type(v)
    if t is int:
        n = v
    elif t is str:
        m = _HTTPSTR(v)
        if not m:
            return None
        n = int(m.group(1))
    elif t is Decimal and v.is_finite() and v == v.to_integral_value():
        n = int(v)
    else:
        return None
    return n if 100 <= n <= 599 else None


def _http_status(src):
    for k in _HTTP_KEYS:
        v = src.get(k)
        if v is not None:
            n = _http(v)
            if n is not None:
                return n
    h = src.get("http")
    if type(h) is dict:
        r = h.get("response")
        for d in (r, h):
            if type(d) is dict:
                v = d.get("status_code")
                if v is None:
                    v = d.get("status")
                n = _http(v)
                if n is not None:
                    return n
    return None


def _truthy_error(e):
    if e is None or e is False:
        return False
    if e is True:
        return True
    if type(e) is str:
        return e.strip().lower() not in ("", "false", "0", "no", "none", "null")
    if type(e) is int or type(e) is Decimal:
        return e != 0
    return True


def _mark(rec, attrs):
    """The library's own mark of a failure."""
    sc = rec.get("status_code")
    if sc is None:
        sc = _first(rec, ("status", "statusCode", "status.code"))
    if type(sc) is dict:
        sc = _first(sc, ("code", "status_code", "statusCode"))
    t = type(sc)
    if t is int:
        if sc == 2:
            return True
    elif t is str:
        if sc.strip().upper() in _ERR_WORDS:
            return True
    if attrs:
        if _truthy_error(attrs.get("error")):
            return True
        o = attrs.get("otel.status_code")
        if type(o) is str and o.strip().upper() in _ERR_WORDS:
            return True
    e = rec.get("error")
    if e is True or (type(e) is str and e.strip().lower() == "true"):
        return True
    return False


def _kv_list(lst, out):
    for it in lst:
        if type(it) is dict:
            k = it.get("key")
            if type(k) is str:
                v = it.get("value")
                if type(v) is dict:
                    for x in v.values():
                        v = x
                        break
                    else:
                        v = None
                elif v is None:
                    for kk in ("vStr", "vLong", "vBool", "vDouble",
                               "stringValue", "intValue", "boolValue"):
                        if kk in it:
                            v = it[kk]
                            break
                out[k] = v


def _to_map(a, out):
    if type(a) is str:
        try:
            a = json.loads(a)
        except Exception:
            return
    if type(a) is dict:
        out.update(a)
    elif type(a) is list:
        _kv_list(a, out)


def _attr_map(rec):
    out = {}
    for key in ("attributes", "tags", "attrs"):
        a = rec.get(key)
        if a is not None:
            _to_map(a, out)
    return out


def _service_str(v):
    t = type(v)
    if t is str:
        s = v.strip()
        low = s.lower()
        if low in _NO_SERVICE or low.startswith("unknown_service"):
            return None
        return s
    if t is dict:
        x = _first(v, ("name", "serviceName", "service_name", "service.name"))
        if type(x) is str:
            return _service_str(x)
    return None


def _service_slow(rec, attrs, ctx):
    v = rec.get("service")
    s = _service_str(v) if v is not None else None
    if s is None:
        for k in _SERVICE_KEYS:
            s = _service_str(rec.get(k))
            if s is not None:
                return s
        for k in ("localEndpoint", "process", "local_endpoint"):
            d = rec.get(k)
            if type(d) is dict:
                s = _service_str(d)
                if s is not None:
                    return s
        r = rec.get("resource")
        if type(r) is dict:
            m = {}
            _to_map(r.get("attributes"), m)
            s = _service_str(m.get("service.name"))
            if s is None:
                s = _service_str(r.get("service.name"))
            if s is None:
                s = _service_str(r.get("service"))
            if s is not None:
                return s
        if attrs:
            s = _service_str(attrs.get("service.name"))
        if s is None and ctx is not None:
            s = _service_str(ctx)
    return s


# ------------------------------------------------------- unwrapping odd lines

def _expand(obj, ctx, depth, out):
    """Collect (span_dict, service_context) pairs from whatever a line held."""
    if depth > 5:
        return
    t = type(obj)
    if t is dict:
        rs = obj.get("resourceSpans")
        if rs is None:
            rs = obj.get("resource_spans")
        if type(rs) is list:
            for r in rs:
                if type(r) is not dict:
                    continue
                svc = ctx
                res = r.get("resource")
                if type(res) is dict:
                    m = {}
                    _to_map(res.get("attributes"), m)
                    svc = m.get("service.name", ctx)
                for key in ("scopeSpans", "scope_spans",
                            "instrumentationLibrarySpans"):
                    ss = r.get(key)
                    if type(ss) is list:
                        for sc in ss:
                            if type(sc) is dict:
                                _expand(sc.get("spans"), svc, depth + 1, out)
            return
        for k in _STRICT_SPAN_KEYS:
            if k in obj:
                out.append((obj, ctx))
                return
        found = False
        for k in _ENVELOPE_KEYS:
            v = obj.get(k)
            tv = type(v)
            if tv is dict or tv is list or (tv is str and v[:1] in "{["
                                            and v):
                svc = obj.get("service", ctx)
                if type(svc) is not str:
                    svc = ctx
                _expand(v, svc, depth + 1, out)
                found = True
        if not found and "id" in obj and _first(obj, ("trace_id",) + _TRACE_KEYS) is not None:
            out.append((obj, ctx))      # Zipkin style: the span id is "id"
    elif t is list:
        for x in obj:
            _expand(x, ctx, depth + 1, out)
    elif t is str:
        s = obj.strip()
        if s[:1] in ("{", "["):
            try:
                _expand(json.loads(s, parse_float=Decimal), ctx, depth + 1, out)
            except Exception:
                return


def _loads_salvage(raw):
    """Second try for a line json.loads refused: BOM, junk around the object."""
    if type(raw) is bytes or type(raw) is bytearray:
        raw = bytes(raw).decode("utf-8", "replace")
    if type(raw) is not str:
        return None
    s = raw.strip().lstrip("\ufeff").strip()
    if not s:
        return None
    try:
        return json.loads(s, parse_float=Decimal)
    except Exception:
        pass
    i = s.find("{")
    j = s.rfind("}")
    if 0 <= i < j:
        try:
            return json.loads(s[i:j + 1], parse_float=Decimal)
        except Exception:
            return None
    return None


# -------------------------------------------------------------------- handler

_WINDOW = 250000   # lines a finished CLIENT span waits for a SERVER twin


class Handler:
    def __init__(self):
        self.done = set()      # span ids already emitted
        self.held = {}         # span id -> (row, is_server, ended, seq)
        self.queue = deque()   # (seq, span id) of finished CLIENT spans held
        self.n = 0
        self.ts_cache = {}
        self.svc_cache = {}

    # ---- one span record -> (span_id, row, ended, kind) or None
    def _clean(self, rec, ctx):
        if not rec.keys().isdisjoint(_NOT_SPAN):
            return None
        for k in _SIGNAL_KEYS:
            v = rec.get(k)
            if type(v) is str:
                low = v.lower()
                if low.startswith("log") or low.startswith("metric"):
                    return None

        # key
        v = rec.get("span_id")
        if v is None:
            v = _first(rec, _SPAN_KEYS)
        if type(v) is str and _HEX16(v):
            sid = v
            if sid == _ZERO16:
                return None
        else:
            sid = _hex_id(v, 16)
            if sid is None:
                return None

        attrs = rec.get("attributes")
        if type(attrs) is not dict or "tags" in rec:
            attrs = _attr_map(rec)

        # health checks are not traffic
        name = rec.get("name")
        if name is None:
            name = _first(rec, _NAME_KEYS)
        if type(name) is str and _HEALTH(name):
            return None
        if attrs:
            for k in _HEALTH_KEYS:
                v = attrs.get(k)
                if type(v) is str and _HEALTH(v):
                    return None

        # trace id
        v = rec.get("trace_id")
        if v is None:
            v = _first(rec, _TRACE_KEYS)
            if v is None:
                lo = _first(rec, ("traceIdLow", "trace_id_low"))
                if lo is not None:
                    v = {"low": lo,
                         "high": _first(rec, ("traceIdHigh", "trace_id_high"))}
        if type(v) is str and _HEX32(v):
            tid = None if v == _ZERO32 else v
        else:
            tid = _hex_id(v, 32) if v is not None else None

        # service
        v = rec.get("service")
        if type(v) is str:
            cache = self.svc_cache
            svc = cache.get(v, 0)
            if svc == 0:
                svc = _service_str(v)
                if len(cache) > 50000:
                    cache.clear()
                cache[v] = svc
            if svc is None:
                svc = _service_slow(rec, attrs, ctx)
        else:
            svc = _service_slow(rec, attrs, ctx)

        # kind
        v = rec.get("kind")
        if type(v) is int:
            kind = _KIND_INT.get(v)
        elif v is None:
            if "kind" in rec:
                kind = "INTERNAL"
            else:
                v = _first(rec, _KIND_KEYS)
                if v is None and attrs:
                    v = attrs.get("span.kind")
                kind = _kind(v)
        else:
            kind = _kind(v)

        # times
        v = rec.get("start_time")
        if v is None:
            v = _first(rec, _START_KEYS)
        st = _time_ns(v, None) if v is not None else None
        started = None
        unit = None
        if st is not None:
            start_ns, unit = st
            sec = start_ns // 1000000000
            if _MIN_SEC <= sec < _MAX_SEC:
                cache = self.ts_cache
                started = cache.get(sec)
                if started is None:
                    started = (_EPOCH + timedelta(seconds=sec)).isoformat() + "Z"
                    if len(cache) > 100000:
                        cache.clear()
                    cache[sec] = started
            else:
                st = None

        dur = None
        ended = False
        d_ns = None
        v = rec.get("end_time")
        if v is None:
            v = _first(rec, _END_KEYS)
        if v is not None and v != 0 and v != "" and v != "0":
            ended = True
            if st is not None:
                en = _time_ns(v, unit)
                if en is not None:
                    d_ns = en[0] - start_ns
                    if d_ns < 0:
                        d_ns = None
        if d_ns is None:
            for k, hint in _DUR_KEYS:
                v = rec.get(k)
                if v is not None:
                    ended = True
                    d_ns = _dur_ns(v, hint or unit)
                    break
        if d_ns is not None:
            q, r = divmod(d_ns, 1000)               # microseconds, half-even
            if r > 500 or (r == 500 and q & 1):
                q += 1
            dur = "%d.%03d" % divmod(q, 1000)

        # error
        hs = None
        if attrs:
            v = attrs.get("http.response.status_code")
            if type(v) is int and 100 <= v <= 599:
                hs = v
            else:
                hs = _http_status(attrs)
        if hs is None:
            hs = _http_status(rec)
        if hs is not None:
            err = hs >= 500 or (hs >= 400 and kind == "CLIENT")
        else:
            err = _mark(rec, attrs)

        return sid, {
            "span_id": sid,
            "trace_id": tid,
            "service": svc,
            "kind": kind,
            "started_at": started,
            "duration_ms": dur,
            "error": err,
        }, ended, kind

    # ---- emit now, hold, or drop
    def _route(self, rec, ctx, out):
        try:
            res = self._clean(rec, ctx)
        except Exception:
            return
        if res is None:
            return
        sid, row, ended, kind = res
        if sid in self.done:
            return                                  # retried batch, late twin
        held = self.held
        server = kind == "SERVER"
        prev = held.get(sid)
        if prev is not None:
            if prev[1] and not server:
                return                              # the SERVER side stays
            if prev[1] == server and prev[2] and not ended:
                return                              # start report after the end
        if ended and kind != "CLIENT":
            if prev is not None:
                del held[sid]
            self.done.add(sid)
            out.append(row)
        else:
            held[sid] = (row, server, ended, self.n)
            if ended:
                self.queue.append((self.n, sid))

    def process(self, raw):
        self.n += 1
        out = []
        try:
            try:
                rec = raw if type(raw) is dict else json.loads(
                    raw, parse_float=Decimal)
            except Exception:
                rec = _loads_salvage(raw)
            if type(rec) is dict and "span_id" in rec:
                self._route(rec, None, out)
            elif rec is not None:
                spans = []
                _expand(rec, None, 0, spans)
                for span, ctx in spans:
                    self._route(span, ctx, out)

            q = self.queue
            if q:
                limit = self.n - _WINDOW
                held = self.held
                while q and q[0][0] <= limit:
                    seq, sid = q.popleft()
                    h = held.get(sid)
                    if h is not None and h[3] == seq and h[2]:
                        del held[sid]
                        self.done.add(sid)
                        out.append(h[0])
        except Exception:
            pass
        return out

    def finalize(self):
        out = []
        done = self.done
        for sid, h in self.held.items():
            if sid not in done:
                done.add(sid)
                out.append(h[0])
        self.held = {}
        self.queue.clear()
        return out
