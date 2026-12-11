from __future__ import annotations
from html import escape
import pendulum


def build_payload_preview_html(
    *,
    title: str,
    body: str,
    file_url: str | None,
    file_content_type: str | None = None,
) -> str:
    """Собрать HTML-страницу с макетом окна агента и блоком вложения."""
    safe_title = escape(title)
    safe_body = escape(body).replace("\n", "<br/>")
    safe_when = escape(pendulum.now().format("DD.MM.YYYY HH:mm"))
    is_html = _is_html(file_content_type)
    is_image = _is_image(file_content_type)

    if file_url:
        safe_src = escape(file_url, quote=True)
        open_btn = f'<a class="open" href="{safe_src}" target="_blank" rel="noopener noreferrer">Подробности</a>'
        if is_html:
            attachment = (
                '<section class="attachment">'
                "<h2>Вложение HTML</h2>"
                '<p class="attachment-hint">Так страница откроется по кнопке «Подробности» '
                "(CSS и script внутри файла выполняются).</p>"
                f'<iframe class="attachment-frame" src="{safe_src}" title="Предпросмотр HTML"></iframe>'
                "</section>"
            )
        elif is_image:
            attachment = (
                '<section class="attachment">'
                "<h2>Вложение</h2>"
                f'<div class="attachment-image"><img src="{safe_src}" alt="Изображение уведомления" /></div>'
                "</section>"
            )
        else:
            attachment = (
                '<section class="attachment">'
                "<h2>Вложение</h2>"
                f'<p><a href="{safe_src}" target="_blank" rel="noopener noreferrer">Открыть файл</a></p>'
                "</section>"
            )
    else:
        open_btn = ""
        attachment = (
            '<section class="attachment muted">'
            "<p>Вложение не загружено — в тосте не будет кнопки «Подробности».</p>"
            "</section>"
        )

    # База URL без последнего сегмента: /api/v1/payloads/{id}/ → ../../ = /api/v1/
    font_regular = "../../preview-fonts/HeliosCond-Regular.ttf"
    font_bold = "../../preview-fonts/HeliosCond-Bold.ttf"

    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Предпросмотр: {safe_title}</title>
  <style>
    @font-face {{
      font-family: HeliosCond;
      src: url("{font_regular}") format("truetype");
      font-weight: 400;
      font-style: normal;
    }}
    @font-face {{
      font-family: HeliosCond;
      src: url("{font_bold}") format("truetype");
      font-weight: 700;
      font-style: normal;
    }}
    :root {{
      --fly-bg: #fbfbfc;
      --fly-border: rgba(32, 33, 36, 0.14);
      --fly-shadow: rgba(32, 33, 36, 0.18);
      --fly-title: #202124;
      --fly-body: #5f6368;
      --fly-muted: #80868b;
      --fly-action: #1a73e8;
      --fly-action-hover: #174ea6;
      --fly-sky: #eef1f4;
      --radius: 10px;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      font-family: HeliosCond, "DejaVu Sans", sans-serif;
      background: linear-gradient(160deg, #d8dde3 0%, #eef1f4 45%, #cfd5dc 100%);
      color: var(--fly-title);
      padding: 32px 16px 48px;
    }}
    .page {{
      width: min(720px, 100%);
      margin: 0 auto;
      display: grid;
      gap: 20px;
    }}
    .toast-wrap {{
      width: min(360px, 100%);
      justify-self: end;
    }}
    .toast {{
      display: flex;
      flex-direction: column;
      gap: 6px;
      padding: 11px 12px;
      background: var(--fly-bg);
      border: 1px solid var(--fly-border);
      border-radius: var(--radius);
      box-shadow: 0 4px 16px var(--fly-shadow);
      font-family: HeliosCond, "DejaVu Sans", sans-serif;
    }}
    .head {{
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 8px;
    }}
    .title {{
      margin: 0;
      flex: 1;
      min-width: 0;
      font-size: 14px;
      font-weight: 700;
      line-height: 1.3;
      color: var(--fly-title);
      word-break: break-word;
    }}
    .close {{
      flex: 0 0 auto;
      width: 24px;
      height: 24px;
      margin: -4px -4px 0 0;
      border: 0;
      border-radius: 6px;
      background: transparent;
      padding: 0;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      transition: background-color 140ms ease;
    }}
    .close:hover {{ background: rgba(32, 33, 36, 0.08); cursor: pointer; }}
    .close:active {{ background: rgba(32, 33, 36, 0.14); }}
    .close svg {{
      display: block;
      width: 14px;
      height: 14px;
      pointer-events: none;
      shape-rendering: geometricPrecision;
    }}
    .body {{
      margin: 0;
      font-size: 13px;
      font-weight: 400;
      line-height: 1.4;
      color: var(--fly-body);
      word-break: break-word;
    }}
    .foot {{
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      gap: 8px;
    }}
    .open {{
      margin: 0;
      padding: 0;
      border: 0;
      background: transparent;
      color: var(--fly-action);
      font: 700 13px HeliosCond, sans-serif;
      text-decoration: none;
      cursor: pointer;
      transition: color 140ms ease;
    }}
    .open:hover {{ color: var(--fly-action-hover); }}
    .when {{
      margin: 0 0 0 auto;
      font-size: 11px;
      font-weight: 400;
      line-height: 1.3;
      color: var(--fly-muted);
      white-space: nowrap;
    }}
    .attachment {{
      background: var(--fly-bg);
      border: 1px solid var(--fly-border);
      border-radius: 8px;
      padding: 14px 16px 16px;
      font-family: HeliosCond, "DejaVu Sans", sans-serif;
    }}
    .attachment.muted {{
      color: var(--fly-muted);
      font-size: 13px;
    }}
    .attachment h2 {{
      margin: 0 0 8px;
      font-size: 15px;
      font-weight: 700;
      color: var(--fly-title);
    }}
    .attachment-hint {{
      margin: 0 0 12px;
      font-size: 12px;
      color: var(--fly-body);
      line-height: 1.4;
    }}
    .attachment-image {{
      display: grid;
      place-items: center;
      background: var(--fly-sky);
      border-radius: 6px;
      overflow: hidden;
      max-height: 360px;
    }}
    .attachment-image img {{
      display: block;
      max-width: 100%;
      max-height: 360px;
      object-fit: contain;
    }}
    .attachment-frame {{
      display: block;
      width: 100%;
      height: min(70vh, 640px);
      border: 1px solid var(--fly-border);
      border-radius: 6px;
      background: #fff;
    }}
  </style>
</head>
<body>
  <div class="page">
    <div class="toast-wrap">
      <article class="toast" aria-label="Предпросмотр уведомления">
        <div class="head">
          <h1 class="title">{safe_title}</h1>
          <button class="close" type="button" title="Закрыть" aria-label="Закрыть">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path fill="#5f6368" d="M19 6.41 17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z"/>
            </svg>
          </button>
        </div>
        <p class="body">{safe_body}</p>
        <div class="foot">
          {open_btn}
          <p class="when">{safe_when}</p>
        </div>
      </article>
    </div>
    {attachment}
  </div>
</body>
</html>
"""


def _is_html(content_type: str | None) -> bool:
    mime = (content_type or "").split(";", 1)[0].strip().lower()
    return mime in {"text/html", "application/xhtml+xml"} or mime.startswith("text/html")


def _is_image(content_type: str | None) -> bool:
    mime = (content_type or "").split(";", 1)[0].strip().lower()
    return mime in {"image/png", "image/jpeg", "image/webp", "image/jpg"}
