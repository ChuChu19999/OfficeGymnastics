from __future__ import annotations
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from core.logger import logger

# В Docker-образе: /home/app/web/frontend_dist. Локально папки нет — SPA не монтируем.
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend_dist"
_ASSET_SUFFIXES = frozenset(
    {
        ".js",
        ".mjs",
        ".css",
        ".wasm",
        ".map",
        ".json",
        ".ico",
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".svg",
        ".webp",
        ".woff",
        ".woff2",
        ".ttf",
        ".eot",
    }
)


def setup_frontend_static(app: FastAPI) -> None:
    """Отдать SPA из образа (после strip /officegym → /assets и /)."""
    index = FRONTEND_DIST / "index.html"
    if not index.is_file():
        logger.info("frontend_dist не найден — SPA из FastAPI не отдается")
        return

    assets_dir = FRONTEND_DIST / "assets"
    dist_root = FRONTEND_DIST.resolve()

    if assets_dir.is_dir():
        asset_names = sorted(p.name for p in assets_dir.iterdir() if p.is_file())
        logger.info("SPA assets ({}): {}", len(asset_names), ", ".join(asset_names[:12]))

        async def serve_asset(file_path: str) -> FileResponse:
            """Отдать файл из frontend_dist/assets."""
            candidate = (assets_dir / file_path).resolve()
            if candidate.is_file() and candidate.is_relative_to(assets_dir.resolve()):
                return FileResponse(candidate)
            raise HTTPException(status_code=404, detail="Not Found")

        app.add_api_route(
            "/assets/{file_path:path}",
            serve_asset,
            methods=["GET"],
            include_in_schema=False,
        )

    async def spa_index() -> FileResponse:
        """Отдать index.html без кэша (чтобы после деплоя не тянулись старые hashes)."""
        return FileResponse(
            index,
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
        )

    async def spa_fallback(full_path: str) -> FileResponse:
        """SPA fallback. Для отсутствующих ассетов — 404, не text/html."""
        if full_path.startswith(("api/", "static/", "assets/")):
            raise HTTPException(status_code=404, detail="Not Found")

        candidate = (FRONTEND_DIST / full_path).resolve()
        if candidate.is_file() and candidate.is_relative_to(dist_root):
            return FileResponse(candidate)

        if Path(full_path).suffix.lower() in _ASSET_SUFFIXES:
            raise HTTPException(status_code=404, detail="Not Found")
        return FileResponse(
            index,
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
        )

    app.add_api_route("/", spa_index, methods=["GET"], include_in_schema=False)
    app.add_api_route("/{full_path:path}", spa_fallback, methods=["GET"], include_in_schema=False)
    logger.info("SPA смонтирован из {}", FRONTEND_DIST)
