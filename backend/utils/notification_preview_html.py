from __future__ import annotations
from html import escape


def build_payload_preview_html(
    *,
    title: str,
    body: str,
    kind_name: str,
    kind_code: str,
    image_url: str | None,
) -> str:
    """Собрать HTML-страницу с макетом всплывающего уведомления в стиле Fly."""
    safe_title = escape(title)
    safe_body = escape(body)
    safe_kind = escape(kind_name)
    safe_code = escape(kind_code)
    if image_url:
        safe_src = escape(image_url, quote=True)
        open_hint = '<p class="open-hint">Нажмите «Открыть изображение», чтобы посмотреть полностью</p>'
        media = f'<div class="media"><img src="{safe_src}" alt="Изображение уведомления" /></div>'
        body_block = f"""
        <div class="content">
          <div class="text">
            <h1 class="title">{safe_title}</h1>
            <p class="body">{safe_body}</p>
            {open_hint}
          </div>
          {media}
        </div>"""
    else:
        body_block = f"""
        <div class="content content-text-only">
          <div class="text">
            <h1 class="title">{safe_title}</h1>
            <p class="body">{safe_body}</p>
          </div>
        </div>"""
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Превью: {safe_title}</title>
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
      width: min(420px, 100%);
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
      border-radius: 8px;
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
      padding: 10px 12px 4px;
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
      display: grid;
      grid-template-columns: 1fr 96px;
      gap: 12px;
      padding: 4px 12px 14px;
      align-items: start;
    }}
    .content-text-only {{
      grid-template-columns: 1fr;
    }}
    .text {{
      min-width: 0;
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
      white-space: pre-wrap;
      word-break: break-word;
    }}
    .open-hint {{
      margin: 10px 0 0;
      font-size: 12px;
      line-height: 1.35;
      color: #333;
    }}
    .media {{
      width: 96px;
      height: 72px;
      border-radius: 2px;
      overflow: hidden;
      background: #d0d0d0;
      border: 1px solid #9a9a9a;
      display: grid;
      place-items: center;
    }}
    .media img {{
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
      background: #fff;
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <p class="hint">
      Макет окна как на Astra Fly (вид «{safe_kind}», код {safe_code}):
      шапка OfficeNotifications и красный крестик. На рабочем месте закрытие — крестик.
    </p>
    <article class="toast" aria-label="Превью уведомления">
      <div class="head">
        <span class="app-name">OfficeNotifications</span>
        <span class="close" title="Закрыть" aria-hidden="true">×</span>
      </div>
      {body_block}
    </article>
  </div>
</body>
</html>
"""
