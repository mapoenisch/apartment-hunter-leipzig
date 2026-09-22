import json
from pathlib import Path

TEMPLATE_PATH = Path(__file__).resolve().parent / "template.html"
DEFAULT_OUTPUT_PATH = Path(__file__).resolve().parent / "index.html"


def _row_to_html(row: dict) -> str:
    score_details = json.loads(row["score_details"]) if row.get("score_details") else {}
    tier = score_details.get("tier", "-")
    score = row.get("score")
    groesse = row.get("groesse_m2")

    return f"""<tr>
  <td>{score if score is not None else '-'}</td>
  <td>{tier}</td>
  <td>{row.get('title', '')}</td>
  <td>{row.get('stadtteil', '')}</td>
  <td>{row.get('kaltmiete', 0):.0f} €</td>
  <td>{f"{groesse:.0f} m²" if groesse else '-'}</td>
  <td>{row.get('source', '')}</td>
  <td>{row.get('status', '')}</td>
  <td><a href="{row.get('link', '#')}" target="_blank">Inserat öffnen</a></td>
</tr>"""


def build_dashboard(rows: list[dict], output_path: Path | None = None) -> Path:
    output_path = output_path or DEFAULT_OUTPUT_PATH
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    rows_html = "\n".join(_row_to_html(row) for row in rows)
    html = template.replace("{{ROWS}}", rows_html)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path
