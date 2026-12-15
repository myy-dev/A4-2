"""Extract normalized fields and mask personal identifiers in free text."""
import re
from datetime import date
from urllib.parse import urlsplit, urlunsplit

# Dotted DNS labels ending in an ASCII TLD. Exclude underscores and trailing hyphens.
HOST = r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,}(?![A-Za-z0-9_-])"
# Local atoms separated by single dots. Korean particles may follow the host.
EMAIL = re.compile(r"(?<![A-Za-z0-9._+@-])([A-Za-z0-9_+-]+(?:\.[A-Za-z0-9_+-]+)*)@(" + HOST + ")")
# HTTP(S) and bare www hosts, optionally port, path, query and fragment in ASCII.
URL = re.compile(r"(?<![A-Za-z0-9_@.-])(?:https?://|www\.)" + HOST +
                 r"(?::[0-9]{1,5})?(?:[/?#][A-Za-z0-9%._~:/?#@!$&'*+,;=\-]*)?", re.I)
# Seoul, provincial, mobile and internet phone numbers. Separators may be omitted.
PHONE = re.compile(r"(?<![0-9-])(02|0(?:1[016789]|[3-6][1-5]|70))[ .-]?([0-9]{3,4})[ .-]?([0-9]{4})(?![0-9-])")
# Four-digit year, Korean markers or a repeated punctuation separator.
DATE = re.compile(r"(?<![0-9])([0-9]{4})(?:년\s*([0-9]{1,2})월\s*([0-9]{1,2})일|"
                  r"([./-])([0-9]{1,2})\4([0-9]{1,2}))(?![0-9])")
# Integer with optional thousands grouping.
NUMBER = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)"
# Match won amounts with a 원 suffix first, including those with a ₩ prefix.
# Reject matches inside a numeric token while allowing list punctuation between amounts.
MONEY = re.compile(
    r"(?:₩\s*|(?<![0-9])(?<![0-9][.,]))" + NUMBER
    + r"(?:\s*[십백천만억]\s*(?:" + NUMBER + r")?)*\s*원"
    + r"|[$₩]\s*" + NUMBER + r"(?![0-9]|[.,][0-9])"
)
# Split a matched won amount into digit groups and single Korean unit multipliers.
PART = re.compile(r"[0-9]+|[십백천만억]")
# Synthetic or real-looking registration and payment numbers, without validation.
RESIDENT = re.compile(r"(?<![0-9])([0-9]{6})[ -]?[1-8][0-9]{6}(?![0-9])")
# Four groups of four digits. Only the last four are retained.
CARD = re.compile(r"(?<![0-9])[0-9]{4}([ -]?)[0-9]{4}\1[0-9]{4}\1([0-9]{4})(?![0-9])")
# A city/province, optional districts, a road name and building number, optional unit.
ADDRESS = re.compile(r"([가-힣]+[시도])\s+(?:[가-힣]+[시군구읍면]\s+){0,3}"
                     r"[가-힣0-9]+(?:로|길)\s*[0-9]+(?:-[0-9]+)?(?:\s*[0-9]+[동호])*")
FIELDS = ("email", "phone", "date", "money", "url")


def amount(raw):
    units = {"십": 10, "백": 100, "천": 1000, "만": 10000, "억": 100000000}
    total = group = 0
    number = None
    for part in PART.findall(raw.replace(",", "")):
        if part.isdigit():
            number = int(part)
        elif units[part] < 10000:
            group += (number if number is not None else 1) * units[part]
            number = None
        else:
            total += (group + (number or 0)) * units[part]
            group, number = 0, None
    return total + group + (number or 0)


def extract(text):
    result = {field: [] for field in FIELDS}
    for match in URL.finditer(text):
        raw = match.group().rstrip(".,;!?")
        url = urlsplit("https://" + raw if raw.lower().startswith("www.") else raw)
        result["url"].append(urlunsplit(url._replace(netloc=url.netloc.lower())))
    # Do not count numbers or emails inside links as independent contact fields.
    body = URL.sub(" ", text)
    result["email"] = [f"{local}@{host.lower()}" for local, host in EMAIL.findall(body)]
    result["phone"] = ["-".join(parts) for parts in PHONE.findall(body)]
    for year, km, kd, _, month, day in DATE.findall(body):
        try:
            value = date(int(year), int(km or month), int(kd or day))
        except ValueError:
            continue
        result["date"].append(value.isoformat())
    result["money"] = [amount(m.group()) for m in MONEY.finditer(body)]
    return result


def mask(text):
    """Replace whole matches, applying longer numeric formats first."""
    patterns = [
        (CARD, r"****-****-****-\2"),
        (RESIDENT, r"\1-*******"),
        (ADDRESS, r"\1 ***"),
        (PHONE, r"\1-****-\3"),
        (EMAIL, r"***@\2"),
    ]
    # Always consume the leftmost complete identifier before looking for the next.
    cursor = 0
    pieces = []
    while cursor < len(text):
        candidates = [(m.start(), rank, m, template)
                      for rank, (pattern, template) in enumerate(patterns)
                      if (m := pattern.search(text, cursor))]
        if not candidates:
            break
        start, _, match, template = min(candidates)
        pieces.extend((text[cursor:start], match.expand(template)))
        cursor = match.end()
    return "".join(pieces) + text[cursor:]
