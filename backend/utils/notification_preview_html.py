from __future__ import annotations
from html import escape


def build_payload_preview_html(
    *,
    title: str,
    body: str,
    image_url: str | None,
) -> str:
    """Собрать HTML-страницу с макетом всплывающего уведомления в стиле Fly."""
    safe_title = escape(title)
    safe_body = escape(body).replace("\n", "<br/>")
    if image_url:
        safe_href = escape(image_url, quote=True)
        open_link = (
            f'<p class="open-link">'
            f'<a href="{safe_href}" target="_blank" rel="noopener noreferrer">'
            f"Открыть изображение"
            f"</a></p>"
        )
    else:
        open_link = ""
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Предпросмотр: {safe_title}</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      font-family: "DejaVu Sans", "Noto Sans", "Segoe UI", system-ui, sans-serif;
      background: #2a2a2a;
      color: #1a1a1a;
      display: grid;
      place-items: center;
      padding: 32px 16px;
    }}
    .wrap {{
      width: min(380px, 100%);
      display: grid;
      gap: 14px;
    }}
    .hint {{
      color: #b0b0b0;
      font-size: 13px;
      line-height: 1.45;
      margin: 0;
    }}
    .toast {{
      background: #e8e8e8;
      border-radius: 6px;
      border: 1px solid #4a4a4a;
      box-shadow: 0 8px 28px rgba(0, 0, 0, 0.45);
      overflow: hidden;
      animation: rise 240ms ease-out;
    }}
    @keyframes rise {{
      from {{ opacity: 0; transform: translateY(8px); }}
      to {{ opacity: 1; transform: translateY(0); }}
    }}
    .head {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 10px 12px 2px;
    }}
    .app-name {{
      font-size: 13px;
      color: #333;
      line-height: 1.2;
    }}
    .close {{
      width: 22px;
      height: 22px;
      border-radius: 50%;
      background: #e53935;
      color: #fff;
      display: grid;
      place-items: center;
      flex: 0 0 auto;
      font-size: 14px;
      font-weight: 700;
      line-height: 1;
      user-select: none;
    }}
    .content {{
      padding: 2px 12px 14px;
    }}
    .title {{
      margin: 0 0 6px;
      font-size: 16px;
      line-height: 1.25;
      font-weight: 700;
      color: #111;
    }}
    .body {{
      margin: 0;
      font-size: 13px;
      line-height: 1.4;
      color: #222;
      word-break: break-word;
    }}
    .open-link {{
      margin: 14px 0 0;
      font-size: 13px;
      line-height: 1.35;
    }}
    .open-link a {{
      color: #1565c0;
      text-decoration: underline;
    }}
    .open-link a:hover {{
      color: #0d47a1;
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <p class="hint">
      Пример как будет отображаться на Astra Fly.
    </p>
    <article class="toast" aria-label="Предпросмотр уведомления">
      <div class="head">
        <span class="app-name">OfficeNotifications</span>
        <span class="close" title="Закрыть" aria-hidden="true">×</span>
      </div>
      <div class="content">
        <h1 class="title">{safe_title}</h1>
        <p class="body">{safe_body}</p>
        {open_link}
      </div>
    </article>
  </div>
</body>
</html>
"""
