from __future__ import annotations
from html import escape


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
    is_html = _is_html(file_content_type)
    is_image = _is_image(file_content_type)

    if file_url:
        safe_src = escape(file_url, quote=True)
        open_btn = f'<a class="details" href="{safe_src}" target="_blank" rel="noopener noreferrer">Подробности</a>'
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

    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Предпросмотр: {safe_title}</title>
  <style>
    :root {{
      --gp-blue: #0079c2;
      --gp-blue-dark: #004a77;
      --gp-sky: #d3ebf8;
      --gp-text: #282828;
      --gp-muted: #5c6b73;
      --gp-white: #ffffff;
      --gp-danger: #e53935;
      --gp-panel: #dce6ed;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      font-family: "DejaVu Sans", "Noto Sans", "Segoe UI", system-ui, sans-serif;
      background: linear-gradient(160deg, #d3ebf8 0%, #f5f5f5 55%, #e8f4fb 100%);
      color: var(--gp-text);
      padding: 32px 16px 48px;
    }}
    .page {{
      width: min(720px, 100%);
      margin: 0 auto;
      display: grid;
      gap: 20px;
    }}
    .hint {{
      color: var(--gp-muted);
      font-size: 13px;
      line-height: 1.45;
      margin: 0;
    }}
    .toast-wrap {{
      width: min(340px, 100%);
      justify-self: end;
    }}
    .toast {{
      background: var(--gp-white);
      border: 1px solid var(--gp-blue);
      overflow: hidden;
      box-shadow: 0 10px 28px rgba(0, 74, 119, 0.22);
    }}
    .head {{
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 8px 10px;
      background: var(--gp-blue);
      color: var(--gp-white);
    }}
    .icon {{
      width: 28px;
      height: 28px;
      flex: 0 0 auto;
    }}
    .title {{
      margin: 0;
      flex: 1;
      min-width: 0;
      font-size: 14px;
      font-weight: 700;
      line-height: 1.25;
      color: var(--gp-white);
      word-break: break-word;
    }}
    .close {{
      width: 28px;
      height: 28px;
      border-radius: 50%;
      border: 1.2px solid rgba(255,255,255,0.9);
      background: rgba(255,255,255,0.22);
      color: var(--gp-white);
      display: grid;
      place-items: center;
      flex: 0 0 auto;
      font-size: 16px;
      font-weight: 700;
      line-height: 1;
      user-select: none;
    }}
    .content {{
      padding: 10px 12px 10px;
      background: var(--gp-white);
    }}
    .body {{
      margin: 0;
      font-size: 13px;
      line-height: 1.35;
      color: var(--gp-muted);
      word-break: break-word;
    }}
    .details {{
      display: inline-block;
      margin-top: 8px;
      color: var(--gp-blue);
      font-size: 12px;
      font-weight: 700;
      text-decoration: none;
      cursor: pointer;
    }}
    .details:hover {{ color: var(--gp-blue-dark); }}
    .attachment {{
      background: var(--gp-white);
      border: 1px solid rgba(0, 121, 194, 0.25);
      border-radius: 8px;
      padding: 14px 16px 16px;
    }}
    .attachment.muted {{
      color: var(--gp-muted);
      font-size: 13px;
    }}
    .attachment h2 {{
      margin: 0 0 8px;
      font-size: 15px;
      color: var(--gp-blue-dark);
    }}
    .attachment-hint {{
      margin: 0 0 12px;
      font-size: 12px;
      color: var(--gp-muted);
      line-height: 1.4;
    }}
    .attachment-image {{
      display: grid;
      place-items: center;
      background: var(--gp-sky);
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
      border: 1px solid rgba(0, 121, 194, 0.2);
      border-radius: 6px;
      background: #fff;
    }}
  </style>
</head>
<body>
  <div class="page">
    <p class="hint">
      Макет окна агента справа снизу: в шапке заголовок, в теле текст и «Подробности».
      Закрытие только крестиком; ссылка окно не закрывает.
    </p>
    <div class="toast-wrap">
      <article class="toast" aria-label="Предпросмотр уведомления">
        <div class="head">
          <svg class="icon" viewBox="0 0 64 64" aria-hidden="true">
            <path fill="#fff" d="M32 10 L54.2 52.3 H9.8 Z"/>
            <rect x="29" y="24" width="6" height="16" rx="2" fill="#0079c2"/>
            <circle cx="32" cy="46" r="3.5" fill="#0079c2"/>
          </svg>
          <h1 class="title">{safe_title}</h1>
          <span class="close" title="Закрыть" aria-hidden="true">×</span>
        </div>
        <div class="content">
          <p class="body">{safe_body}</p>
          {open_btn}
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
