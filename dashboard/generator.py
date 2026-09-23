import html
import json
from pathlib import Path

TEMPLATE_PATH = Path(__file__).resolve().parent / "template.html"
DEFAULT_OUTPUT_PATH = Path(__file__).resolve().parent / "index.html"


def _validate_url(url: str | None) -> str:
    """Validate URL to prevent javascript: and other dangerous schemes."""
    if not url or not isinstance(url, str):
        return "#"
    if url.startswith(("http://", "https://")):
        return url
    return "#"


def _row_to_html(row: dict) -> str:
    # Parse score_details with error handling
    score_details_raw = row.get("score_details")
    try:
        score_details = json.loads(score_details_raw) if score_details_raw else {}
    except json.JSONDecodeError:
        score_details = {}

    tier = score_details.get("tier", "-")
    listing_id = row.get("id")
    score = row.get("score")
    groesse = row.get("groesse_m2")
    warmmiete = row.get("warmmiete")

    # HTML-escape all string fields to prevent XSS
    title = html.escape(row.get("title") or "")
    stadtteil = html.escape(row.get("stadtteil") or "")
    source = html.escape(row.get("source") or "")
    status = html.escape(row.get("status") or "")
    tier = html.escape(str(tier))

    # Validate and escape the link URL
    link = _validate_url(row.get("link"))
    link_escaped = html.escape(link)

    warmmiete_str = f"{warmmiete:.0f} €" if warmmiete is not None else "-"
    groesse_str = f"{groesse:.0f} m²" if groesse is not None else "-"
    score_str = html.escape(str(score)) if score is not None else "-"
    # "–" statt "nein": Immowelt und Kleinanzeigen liefern gar keine WBS-Angabe.
    wbs_zelle = '<td class="wbs-ja">ja</td>' if row.get("wbs_pflicht") else "<td>–</td>"
    id_str = html.escape(str(listing_id)) if listing_id is not None else "-"

    return f"""<tr>
  <td>{id_str}</td>
  <td>{score_str}</td>
  <td>{tier}</td>
  <td>{title}</td>
  <td>{stadtteil}</td>
  <td>{warmmiete_str}</td>
  <td>{groesse_str}</td>
  {wbs_zelle}
  <td>{source}</td>
  <td>{status}</td>
  <td><a href="{link_escaped}" target="_blank" rel="noopener noreferrer">Inserat öffnen</a></td>
</tr>"""


def build_dashboard(rows: list[dict], output_path: Path | None = None) -> Path:
    output_path = output_path or DEFAULT_OUTPUT_PATH
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    rows_html = "\n".join(_row_to_html(row) for row in rows)
    html_content = template.replace("{{ROWS}}", rows_html)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html_content, encoding="utf-8")
    return output_path
