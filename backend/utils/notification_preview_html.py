"""Сборка HTML-превью уведомления для просмотра в браузере."""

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
    """Собрать HTML-страницу с макетом всплывающего уведомления."""
    safe_title = escape(title)
    safe_body = escape(body)
    safe_kind = escape(kind_name)
    safe_code = escape(kind_code)
    if image_url:
        safe_src = escape(image_url, quote=True)
        media = f'<div class="media"><img src="{safe_src}" alt="Картинка уведомления" /></div>'
    else:
        media = '<div class="media media-empty">Без картинки</div>'
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Превью: {safe_title}</title>
  <style>
    :root {{
      --bg: #e8edf2;
      --card: #ffffff;
      --text: #1a1f26;
      --muted: #5c6b7a;
      --accent: #2f6fed;
      --shadow: 0 12px 40px rgba(20, 40, 70, 0.18);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      font-family: "Segoe UI", "DejaVu Sans", system-ui, sans-serif;
      background:
        radial-gradient(1200px 600px at 10% -10%, #d7e6ff 0%, transparent 55%),
        radial-gradient(900px 500px at 100% 0%, #cfe8df 0%, transparent 50%),
        var(--bg);
      color: var(--text);
      display: grid;
      place-items: center;
      padding: 32px 16px;
    }}
    .wrap {{
      width: min(560px, 100%);
      display: grid;
      gap: 16px;
    }}
    .hint {{
      color: var(--muted);
      font-size: 14px;
      line-height: 1.45;
    }}
    .hint code {{
      font-family: ui-monospace, Consolas, monospace;
      font-size: 12px;
      background: #f3f6fa;
      padding: 1px 6px;
      border-radius: 4px;
    }}
    .toast {{
      background: var(--card);
      border-radius: 14px;
      box-shadow: var(--shadow);
      border: 1px solid rgba(30, 50, 80, 0.08);
      overflow: hidden;
      animation: rise 280ms ease-out;
    }}
    @keyframes rise {{
      from {{ opacity: 0; transform: translateY(10px); }}
      to {{ opacity: 1; transform: translateY(0); }}
    }}
    .head {{
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 12px 14px 0;
      color: var(--muted);
      font-size: 12px;
    }}
    .dot {{
      width: 10px;
      height: 10px;
      border-radius: 50%;
      background: var(--accent);
      flex: 0 0 auto;
    }}
    .row {{
      display: grid;
      grid-template-columns: 96px 1fr;
      gap: 14px;
      padding: 12px 14px 16px;
      align-items: start;
    }}
    .media {{
      width: 96px;
      height: 96px;
      border-radius: 10px;
      overflow: hidden;
      background: #eef3f8;
      display: grid;
      place-items: center;
      border: 1px solid rgba(30, 50, 80, 0.08);
    }}
    .media img {{
      width: 100%;
      height: 100%;
      object-fit: contain;
      display: block;
      background: #fff;
    }}
    .media-empty {{
      color: var(--muted);
      font-size: 12px;
      text-align: center;
      padding: 8px;
    }}
    .title {{
      margin: 0 0 6px;
      font-size: 16px;
      line-height: 1.3;
      font-weight: 650;
    }}
    .body {{
      margin: 0;
      font-size: 14px;
      line-height: 1.45;
      color: #243040;
      white-space: pre-wrap;
      word-break: break-word;
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <p class="hint">
      Превью того, как примерно увидит сотрудник заголовок, текст и картинку.
      На Astra оформление окна системы может чуть отличаться.
      Вид: <strong>{safe_kind}</strong> (<code>{safe_code}</code>).
    </p>
    <article class="toast" aria-label="Превью уведомления">
      <div class="head"><span class="dot"></span><span>Office Notifications</span></div>
      <div class="row">
        {media}
        <div>
          <h1 class="title">{safe_title}</h1>
          <p class="body">{safe_body}</p>
        </div>
      </div>
    </article>
  </div>
</body>
</html>
"""
