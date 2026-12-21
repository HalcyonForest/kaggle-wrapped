"""Package a readable, standalone Python file for attaching to a chat or agent."""

import base64
import gzip
from pathlib import Path

from kaggle_wrapped import report_template

HERE = Path(__file__).resolve().parent


def build() -> str:
    source = (HERE / "kaggle_wrapped.py").read_text(encoding="utf-8")
    visits = (HERE / "visits.py").read_text(encoding="utf-8")
    places = (HERE / "assets" / "places.tsv").read_bytes()
    source = source.replace('(HERE / "assets" / "places.tsv").read_text(encoding="utf-8")',
                            f'gzip.decompress(base64.b64decode({base64.b64encode(gzip.compress(places, mtime=0))!r})).decode("utf-8")')
    template = report_template()
    if '"""' in template or source.count("from visits import visit_days") != 1:
        raise ValueError("Check template quoting and the visit_days import before packaging.")
    # Bundle the two local imports and leave the rest of the CLI unchanged.
    start = source.index("def report_template()")
    end = source.index("def read_report(")
    source = (source[:start] + visits + '\n\ndef report_template() -> str:\n    return r"""'
              + template + '"""\n\n\n' + source[end:])
    source = source.replace("                from visits import visit_days\n", "")
    compile(source, "kaggle_wrapped.py", "exec")
    return source


if __name__ == "__main__":
    target = HERE / "dist" / "kaggle_wrapped.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build(), encoding="utf-8")
    print(target)
