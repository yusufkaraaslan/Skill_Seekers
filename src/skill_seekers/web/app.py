"""FastAPI application exposing the Skill Seekers toolchain to the HUD.

Serves:

- ``/api/*``   — JSON API for skills, projects, jobs, create, library,
  marketplaces, MCP tools and settings.
- ``/*``       — the built single-page app from ``ui/dist`` (when present).

Run with: ``skill-seekers ui`` (see cli/ui_command.py).
"""

from __future__ import annotations

import http.client
import importlib.util
import json
import os
import re
import hashlib
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import market, registry
from .clis import detect_clis
from .jobs import Job, get_job_manager
from .paths import (
    load_settings,
    save_settings,
    workspace_dir,
    safe_name,
    state_transaction,
    atomic_write,
)
from .sources import detect_source

# The built frontend ships *inside* the package as ``skill_seekers/web/dist`` so
# it is present in installed wheels (Vite builds straight into this directory).
# A repo-checkout location (``ui/dist``) is kept as a fallback for older builds.
_PACKAGED_DIST = Path(__file__).resolve().parent / "dist"
_CHECKOUT_DIST = Path(__file__).resolve().parents[3] / "ui" / "dist"


def _resolve_dist_dir() -> Path:
    """Return the first existing built-frontend directory (packaged, then checkout)."""
    for candidate in (_PACKAGED_DIST, _CHECKOUT_DIST):
        if candidate.is_dir():
            return candidate
    return _PACKAGED_DIST


DIST_DIR = _resolve_dist_dir()

OFFICIAL_API_BASE = "https://api.skillseekersweb.com"
_official_cache: dict[str, Any] = {"at": 0.0, "configs": None, "total": 0}
OFFICIAL_CACHE_TTL = 180.0


def fetch_official_configs() -> tuple[list[dict[str, Any]], bool]:
    """List configs from the official remote registry (offline-tolerant).

    Returns:
        (configs, connected) — configs is [] when the API is unreachable.
    """
    import time

    import httpx

    now = time.time()
    if _official_cache["configs"] is not None and now - _official_cache["at"] < OFFICIAL_CACHE_TTL:
        return _official_cache["configs"], True
    try:
        resp = httpx.get(f"{OFFICIAL_API_BASE}/api/configs", timeout=8.0)
        resp.raise_for_status()
        data = resp.json()
        configs = data.get("configs", [])
        _official_cache.update(
            {"at": now, "configs": configs, "total": data.get("total", len(configs))}
        )
        return configs, True
    except Exception:  # noqa: BLE001 — registry unreachable: degrade gracefully
        return [], False


_cli_cache: dict[str, Any] = {"at": 0.0, "data": None}
CLI_CACHE_TTL = 60.0


def cached_detect_clis() -> list[dict[str, Any]]:
    """detect_clis with a TTL cache (binary probing spawns subprocesses)."""
    import time

    now = time.time()
    if _cli_cache["data"] is None or now - _cli_cache["at"] > CLI_CACHE_TTL:
        _cli_cache["data"] = detect_clis()
        _cli_cache["at"] = now
    return _cli_cache["data"]


API_KEY_PROVIDERS: dict[str, str] = {
    "ANTHROPIC_API_KEY": "anthropic",
    "GOOGLE_API_KEY": "google",
    "OPENAI_API_KEY": "openai",
    "MOONSHOT_API_KEY": "moonshot",
    "MINIMAX_API_KEY": "minimax",
    "GITHUB_TOKEN": "github",
}

# Skill Seekers' own MCP server. There is no `skill-seekers-mcp` entry point;
# the server runs as a module (see the repo's .mcp.json). HTTP transport is
# `--http --port N` (default 8000) and serves SSE at /sse.
MCP_STDIO_MODULE = "mcp"  # the [mcp] extra — what makes the module runnable
MCP_STDIO_COMMAND = "python -m skill_seekers.mcp.server_fastmcp"
MCP_HTTP_HOST = "127.0.0.1"
MCP_HTTP_PORT = 8000
MCP_HTTP_TIMEOUT = 0.5
MCP_HEALTH_PATH = "/health"
MCP_SERVER_NAME_PREFIX = "skill-seeker"


def probe_mcp_status() -> dict[str, Any]:
    """Probe stdio (module importable) and HTTP (/health fingerprint) transports."""
    try:
        stdio_state = "installed" if importlib.util.find_spec(MCP_STDIO_MODULE) else "missing"
    except Exception:  # noqa: BLE001 — a misbehaving meta-path finder must not 500 the status route
        stdio_state = "missing"
    http_state = "down"
    conn = http.client.HTTPConnection(MCP_HTTP_HOST, MCP_HTTP_PORT, timeout=MCP_HTTP_TIMEOUT)
    try:
        conn.request("GET", MCP_HEALTH_PATH)
        resp = conn.getresponse()
        body = resp.read()
        if resp.status == 200:
            data = json.loads(body)
            server = data.get("server") if isinstance(data, dict) else None
            if isinstance(server, str) and server.startswith(MCP_SERVER_NAME_PREFIX):
                http_state = "live"
    except Exception:  # noqa: BLE001 — best-effort probe: any failure means "down", never a 500
        pass
    finally:
        conn.close()
    return {
        "stdio": {"state": stdio_state, "command": MCP_STDIO_COMMAND},
        "http": {
            "state": http_state,
            "host": MCP_HTTP_HOST,
            "port": MCP_HTTP_PORT,
            "url": f"http://{MCP_HTTP_HOST}:{MCP_HTTP_PORT}/sse",
        },
    }


MCP_TOOLS: list[dict[str, str]] = [
    # Core
    {
        "name": "list_configs",
        "desc": "List preset configurations",
        "category": "Core",
        "nl": "What presets are available?",
    },
    {
        "name": "generate_config",
        "desc": "Generate config from docs URL",
        "category": "Core",
        "nl": "Make a config for docs.react.dev",
    },
    {
        "name": "validate_config",
        "desc": "Validate config structure",
        "category": "Core",
        "nl": "Is my godot.json valid?",
    },
    {
        "name": "estimate_pages",
        "desc": "Estimate page count",
        "category": "Core",
        "nl": "How big is the Django docs site?",
    },
    {
        "name": "scrape_docs",
        "desc": "Scrape documentation",
        "category": "Core",
        "nl": "Scrape the React documentation",
    },
    {
        "name": "package_skill",
        "desc": "Package to platform bundle",
        "category": "Core",
        "nl": "Package output/react for Claude",
    },
    {
        "name": "upload_skill",
        "desc": "Upload to platform",
        "category": "Core",
        "nl": "Upload react-pro to Claude",
    },
    {
        "name": "enhance_skill",
        "desc": "AI enhancement",
        "category": "Core",
        "nl": "Enhance the fastapi skill",
    },
    {
        "name": "install_skill",
        "desc": "Complete workflow",
        "category": "Core",
        "nl": "Install django docs as a skill",
    },
    # Extended
    {
        "name": "scrape_github",
        "desc": "GitHub repository analysis",
        "category": "Extended",
        "nl": "Analyze facebook/react repo",
    },
    {
        "name": "scrape_pdf",
        "desc": "PDF extraction",
        "category": "Extended",
        "nl": "Extract this PDF manual",
    },
    {
        "name": "scrape_video",
        "desc": "Video transcript extraction",
        "category": "Extended",
        "nl": "Pull code from this tutorial",
    },
    {
        "name": "scrape_codebase",
        "desc": "Local codebase analysis",
        "category": "Extended",
        "nl": "Scan my project folder",
    },
    {
        "name": "scrape_generic",
        "desc": "Generic scraper (10+ source types)",
        "category": "Extended",
        "nl": "Scrape this Confluence space",
    },
    {
        "name": "sync_config",
        "desc": "Sync config from remote source",
        "category": "Extended",
        "nl": "Sync my presets from the registry",
    },
    {
        "name": "detect_patterns",
        "desc": "Pattern detection",
        "category": "Extended",
        "nl": "Find patterns in this codebase",
    },
    {
        "name": "extract_test_examples",
        "desc": "Examples from tests",
        "category": "Extended",
        "nl": "Pull usage examples from tests",
    },
    {
        "name": "build_how_to_guides",
        "desc": "Generate how-to guides",
        "category": "Extended",
        "nl": "Build how-to guides for axum",
    },
    {
        "name": "extract_config_patterns",
        "desc": "Extract config patterns",
        "category": "Extended",
        "nl": "Extract config patterns",
    },
    # Config sources
    {
        "name": "add_config_source",
        "desc": "Register git repo as config source",
        "category": "Config Sources",
        "nl": "Add our team preset repo",
    },
    {
        "name": "list_config_sources",
        "desc": "List registered sources",
        "category": "Config Sources",
        "nl": "Show my config sources",
    },
    {
        "name": "remove_config_source",
        "desc": "Remove config source",
        "category": "Config Sources",
        "nl": "Remove the old preset repo",
    },
    {
        "name": "fetch_config",
        "desc": "Fetch configs from git",
        "category": "Config Sources",
        "nl": "Fetch latest from the registry",
    },
    {
        "name": "submit_config",
        "desc": "Submit config to source",
        "category": "Config Sources",
        "nl": "Submit my godot config",
    },
    # Splitting
    {
        "name": "split_config",
        "desc": "Split large config",
        "category": "Splitting",
        "nl": "Split the godot config by topic",
    },
    {
        "name": "generate_router",
        "desc": "Generate router skill",
        "category": "Splitting",
        "nl": "Make a router for split configs",
    },
    # Publishing
    {
        "name": "push_config",
        "desc": "Push validated config to source repo",
        "category": "Publishing",
        "nl": "Push react.json to my fork",
    },
    # Marketplace
    {
        "name": "add_marketplace",
        "desc": "Register marketplace repository",
        "category": "Marketplace",
        "nl": "Add the anthropic skills market",
    },
    {
        "name": "list_marketplaces",
        "desc": "List registered marketplaces",
        "category": "Marketplace",
        "nl": "Show connected marketplaces",
    },
    {
        "name": "remove_marketplace",
        "desc": "Remove marketplace",
        "category": "Marketplace",
        "nl": "Disconnect the community market",
    },
    {
        "name": "publish_to_marketplace",
        "desc": "Publish skill to marketplace",
        "category": "Marketplace",
        "nl": "Publish godot-shader-lab",
    },
    # Vector DB
    {
        "name": "export_to_weaviate",
        "desc": "Export to Weaviate",
        "category": "Vector DB",
        "nl": "Export react to Weaviate",
    },
    {
        "name": "export_to_chroma",
        "desc": "Export to ChromaDB",
        "category": "Vector DB",
        "nl": "Push docs to Chroma",
    },
    {
        "name": "export_to_faiss",
        "desc": "Export to FAISS",
        "category": "Vector DB",
        "nl": "Build a FAISS index",
    },
    {
        "name": "export_to_qdrant",
        "desc": "Export to Qdrant",
        "category": "Vector DB",
        "nl": "Upsert into Qdrant",
    },
    # Workflows
    {
        "name": "list_workflows",
        "desc": "List all workflows",
        "category": "Workflows",
        "nl": "List workflow presets",
    },
    {
        "name": "get_workflow",
        "desc": "Get workflow YAML",
        "category": "Workflows",
        "nl": "Show security-focus.yaml",
    },
    {
        "name": "create_workflow",
        "desc": "Create new workflow",
        "category": "Workflows",
        "nl": "Create an api-review workflow",
    },
    {
        "name": "update_workflow",
        "desc": "Update workflow",
        "category": "Workflows",
        "nl": "Tweak the security preset",
    },
    {
        "name": "delete_workflow",
        "desc": "Delete workflow",
        "category": "Workflows",
        "nl": "Delete the old preset",
    },
]


# ── request models ────────────────────────────────────────────────────────────


class SourceEntry(BaseModel):
    type: str = "auto"
    input: str


class CreateRequest(BaseModel):
    entries: list[SourceEntry]
    name: str = ""
    description: str = ""
    targets: list[str] = []
    flags: dict[str, Any] = {}


class MoveRequest(BaseModel):
    ids: list[str]
    dest: str


class IdsRequest(BaseModel):
    ids: list[str]


class PortRequest(BaseModel):
    ids: list[str]
    cli: str
    ai: bool = False
    agent: str = "claude"
    replace: bool = False


class PackageRequest(BaseModel):
    targets: list[str] = ["claude"]


class ContentRequest(BaseModel):
    content: str
    revision: str | None = None


class ProjectRequest(BaseModel):
    path: str


class SourceRepoRequest(BaseModel):
    repo: str
    name: str = ""
    branch: str = "main"


class MarketplaceRequest(BaseModel):
    repo: str
    name: str = ""
    branch: str = "main"


class InstallRequest(BaseModel):
    path: str
    kind: str = "skill"
    name: str = ""
    clis: list[str] = []
    replace: bool = False


class PublishRequest(BaseModel):
    skill_name: str
    marketplace: str
    category: str = "community"


class BuildRequest(BaseModel):
    config_path: str
    name: str = ""


class FetchOfficialRequest(BaseModel):
    name: str


class KeyRequest(BaseModel):
    name: str
    value: str


class DefaultsRequest(BaseModel):
    settings: dict[str, Any]


# ── app factory ───────────────────────────────────────────────────────────────


def create_app(root: Path | None = None) -> FastAPI:
    """Build the FastAPI app bound to a workspace root directory."""
    root = (root or Path.cwd()).resolve()
    jobs = get_job_manager()

    @asynccontextmanager
    async def lifespan(_app):
        yield
        jobs.shutdown(root)

    app = FastAPI(title="Skill Seekers UI", version="3.9.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type"],
    )

    @app.middleware("http")
    async def local_access(request: Request, call_next):
        # Parse bracketed IPv6 hosts correctly (split(':') rejects ::1).
        try:
            host = urlsplit("//" + request.headers.get("host", ""))
            if host.hostname not in {"localhost", "127.0.0.1", "::1"} or host.username is not None:
                return JSONResponse({"detail": "Invalid host header"}, status_code=400)
        except ValueError:
            return JSONResponse({"detail": "Invalid host header"}, status_code=400)
        origin = request.headers.get("origin")
        if request.url.path.startswith("/api/"):
            if origin:
                allowed = {
                    f"{request.url.scheme}://{request.url.netloc}",
                    "http://localhost:3000",
                    "http://127.0.0.1:3000",
                }
                if origin not in allowed:
                    return JSONResponse({"detail": "Untrusted browser origin"}, status_code=403)
            elif request.headers.get("sec-fetch-site") == "cross-site":
                return JSONResponse(
                    {"detail": "Cross-site API access is disabled"}, status_code=403
                )
            if (
                request.method in ("POST", "PUT", "DELETE")
                and request.headers.get("content-length", "0") != "0"
                and request.headers.get("content-type", "").split(";")[0] != "application/json"
            ):
                return JSONResponse({"detail": "JSON request required"}, status_code=415)
        return await call_next(request)

    @app.exception_handler(FileExistsError)
    async def conflict(_request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=409)

    @app.exception_handler(ValueError)
    async def invalid(_request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=400)

    def capabilities() -> dict[str, Any]:
        from skill_seekers.cli.adaptors import list_platforms
        from skill_seekers.cli.arguments.create import UNIVERSAL_ARGUMENTS

        return {
            "targets": list_platforms(),
            "agents": UNIVERSAL_ARGUMENTS["agent"]["kwargs"]["choices"],
        }

    def validate_targets(targets: list[str]) -> None:
        unknown = set(targets) - set(capabilities()["targets"])
        if unknown:
            raise HTTPException(400, f"Unsupported package targets: {', '.join(sorted(unknown))}")

    def submit_job(job_type, label, detail, spec, meta=None):
        settings = load_settings()
        spec = {
            "cwd": str(root),
            "output_dir": str(workspace_dir(root, "output")),
            "configs_dir": str(workspace_dir(root, "configs")),
            **spec,
        }
        if job_type in ("scan", "enhance"):
            spec.setdefault("agent", settings["default_agent"])
        if job_type == "create":
            if spec.get("flags", {}).get("dry_run"):
                meta = {**(meta or {}), "preview": True}
            else:
                destination = Path(spec["output_dir"]) / spec["name"]
                meta = {**(meta or {}), "skillId": registry.skill_id_for(destination)}
        elif spec.get("skill_dir"):
            meta = {**(meta or {}), "skillId": registry.skill_id_for(Path(spec["skill_dir"]))}
        return jobs.submit(job_type, label, detail, spec, meta)

    def skills_payload() -> list[dict[str, Any]]:
        settings = load_settings()
        return registry.discover_skills(root, settings.get("enabled_clis") or None)

    def skill_dir_for(skill_id: str) -> Path:
        try:
            return registry.resolve_skill(root, skill_id)
        except KeyError:
            raise HTTPException(
                status_code=404, detail=f"unknown or ambiguous skill: {skill_id}"
            ) from None

    def require_seeker(skill_ids: list[str]) -> None:
        """Refuse to mutate skills Skill Seekers does not own (plugin / manual)."""
        for sid in skill_ids:
            try:
                origin = registry.origin_of(root, sid)
            except KeyError:
                raise HTTPException(status_code=404, detail=f"unknown skill: {sid}") from None
            if origin != "seeker":
                raise HTTPException(
                    status_code=403,
                    detail=f"skill '{sid}' is managed outside Skill Seekers",
                )

    def on_job_done(job: Job) -> None:
        """Post-completion hooks: ingest scan results, refresh registry state."""
        if job.spec.get("cwd") != str(root):
            return
        if job.type == "scan" and job.status != "done" and job.meta.get("project_id"):
            project = registry.get_project(job.meta["project_id"])
            if project:
                project.update(status="failed", error=job.error or "Scan failed")
                registry.save_project(project)
        if job.type == "scan" and job.status == "done" and job.meta.get("project_id"):
            out_dir = Path(
                job.spec.get("out")
                or workspace_dir(root, "configs") / "scanned" / job.meta.get("project_slug", "")
            )
            frameworks = []
            if out_dir.is_dir():
                for cfg in sorted(out_dir.glob("*.json")):
                    try:
                        data = json.loads(cfg.read_text(encoding="utf-8"))
                        frameworks.append(
                            {
                                "name": str(data.get("name") or cfg.stem),
                                "version": str(data.get("version") or "—"),
                            }
                        )
                    except (OSError, ValueError):
                        continue
            registry.update_project_scan(job.meta["project_id"], frameworks, len(frameworks))
            registry.log_activity("scan", f"{job.label} scan: {len(frameworks)} configs emitted")
        if job.type == "create" and job.status == "done" and not job.meta.get("preview"):
            registry.log_activity("create", f"{job.label} created ({job.detail})")
        if job.type == "port" and job.status == "done":
            registry.log_activity("port", job.detail)

    jobs.register_hook(on_job_done, key=str(root))
    for interrupted in jobs.list(root):
        if (
            interrupted["type"] == "scan"
            and interrupted["status"] == "failed"
            and interrupted["meta"].get("project_id")
        ):
            project = registry.get_project(interrupted["meta"]["project_id"])
            if project and project.get("status") == "scanning":
                project.update(status="failed", error=interrupted.get("error"))
                registry.save_project(project)

    @app.get("/api/capabilities")
    def get_capabilities() -> dict[str, Any]:
        return capabilities()

    from .context import HudContext
    from .routes import register_all

    ctx = HudContext(
        root=root,
        jobs=jobs,
        submit_job=submit_job,
        skill_dir_for=skill_dir_for,
        require_seeker=require_seeker,
        capabilities=capabilities,
        validate_targets=validate_targets,
        cached_detect_clis=cached_detect_clis,
    )
    register_all(app, ctx)

    # ── health & overview ────────────────────────────────────────────────

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "root": str(root), "running": jobs.running_count()}

    @app.get("/api/overview")
    def overview() -> dict[str, Any]:
        return {
            "skills": [
                {k: v for k, v in s.items() if k not in ("content", "files")}
                for s in skills_payload()
            ],
            "jobs": jobs.list(root),
            "clis": cached_detect_clis(),
            "projects": registry.list_projects(),
            "activity": registry.list_activity(),
            "mcpToolCount": len(MCP_TOOLS),
        }

    # ── skills ───────────────────────────────────────────────────────────

    @app.get("/api/skills")
    def list_skills() -> list[dict[str, Any]]:
        return skills_payload()

    @app.post("/api/skills/move")
    def move_skills(req: MoveRequest) -> dict[str, Any]:
        require_seeker(req.ids)
        if req.dest != "global" and not registry.get_project(req.dest):
            raise HTTPException(404, "Unknown project")
        registry.move_skills([registry.skill_id_for(skill_dir_for(i)) for i in req.ids], req.dest)
        dest_name = "global scope" if req.dest == "global" else req.dest
        registry.log_activity("move", f"moved {len(req.ids)} skill(s) → {dest_name}")
        return {"ok": True}

    @app.post("/api/skills/delete")
    def delete_skills(req: IdsRequest) -> dict[str, Any]:
        require_seeker(req.ids)
        processed = registry.delete_skills(req.ids, root)
        registry.log_activity(
            "delete", f"deleted {len(processed)} skill(s): {', '.join(processed)}"
        )
        return {"ok": True, "deleted": processed}

    @app.get("/api/skills/archived")
    def archived_skills() -> list[dict[str, Any]]:
        return registry.list_archived(root)

    @app.post("/api/skills/archived/{archive_id}/restore")
    def restore_skill(archive_id: str) -> dict[str, Any]:
        try:
            dest = registry.restore_skill(root, archive_id)
        except KeyError:
            raise HTTPException(404, "Unknown archived skill") from None
        return {"ok": True, "path": str(dest)}

    @app.post("/api/skills/port")
    def port_skills(req: PortRequest) -> dict[str, Any]:
        from .clis import spec_by_id
        from .installer import installation_path

        try:
            spec_by_id(req.cli)
        except KeyError:
            raise HTTPException(400, "Unsupported CLI") from None
        if not any(c["id"] == req.cli and c["detected"] for c in cached_detect_clis()):
            raise HTTPException(400, f"{req.cli} is not detected on this machine")
        if req.ai:
            raise HTTPException(400, "AI conversion is unavailable; use standard installation")
        dirs = [str(skill_dir_for(i)) for i in req.ids]
        for source in map(Path, dirs):
            dest = installation_path(source.stem if source.is_file() else source.name, req.cli)
            if dest.exists() and dest.resolve() != source.resolve() and not req.replace:
                raise FileExistsError(f"{dest} already exists; enable replacement to overwrite it")
        job = submit_job(
            "port",
            f"{len(dirs)} skill(s) → {req.cli}",
            f"install to {req.cli}",
            {"type": "port", "skill_dirs": dirs, "cli": req.cli, "replace": req.replace},
        )
        return {"ok": True, "job": job.to_dict()}

    @app.post("/api/skills/{skill_id}/enhance")
    def enhance_skill(skill_id: str) -> dict[str, Any]:
        require_seeker([skill_id])
        skill_dir = skill_dir_for(skill_id)
        settings = load_settings()
        job = submit_job(
            "enhance",
            skill_dir.name,
            "AI enhancement pass",
            {
                "type": "enhance",
                "skill_dir": str(skill_dir),
                "agent": settings.get("default_agent") or "claude",
                "cwd": str(root),
            },
        )
        registry.log_activity("enhance", f"{skill_dir.name} enhancement queued")
        return {"ok": True, "job": job.to_dict()}

    @app.post("/api/skills/{skill_id}/package")
    def package_skill(skill_id: str, req: PackageRequest) -> dict[str, Any]:
        validate_targets(req.targets)
        skill_dir = skill_dir_for(skill_id)
        spec: dict[str, Any] = {
            "type": "package",
            "skill_dir": str(skill_dir),
            "targets": req.targets,
            "cwd": str(root),
        }
        spec["output_dir"] = str(workspace_dir(root, "output") / "_packages")
        job = submit_job(
            "package",
            f"{skill_dir.name} → {', '.join(req.targets)}",
            f"package {skill_dir.name} for {len(req.targets)} target(s)",
            spec,
        )
        registry.log_activity("package", f"{skill_dir.name} packaging → {', '.join(req.targets)}")
        return {"ok": True, "job": job.to_dict()}

    @app.get("/api/skills/{skill_id}/content")
    def get_skill_content(skill_id: str) -> dict[str, Any]:
        path = skill_dir_for(skill_id)
        content_path = path if path.is_file() else path / "SKILL.md"
        raw = content_path.read_bytes()
        return {
            "content": raw.decode("utf-8", errors="replace"),
            "revision": hashlib.sha256(raw).hexdigest(),
            "files": registry.list_skill_files(path) if path.is_dir() else [],
        }

    @app.put("/api/skills/{skill_id}/content")
    def save_skill_content(skill_id: str, req: ContentRequest) -> dict[str, Any]:
        require_seeker([skill_id])
        skill_dir = skill_dir_for(skill_id)
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            raise HTTPException(status_code=404, detail="SKILL.md not found")
        # Consult the job manager BEFORE entering the state transaction: JobManager
        # takes its own lock and then the state lock, so nesting them the other
        # way round here would be an ABBA deadlock.
        if any(
            j["status"] in ("running", "queued", "cancelling")
            and j["type"] == "enhance"
            and j["label"] in (skill_id, skill_dir.name)
            for j in jobs.list(root)
        ):
            raise HTTPException(409, "Wait for enhancement to finish before saving")
        with state_transaction():
            revision = hashlib.sha256(skill_md.read_bytes()).hexdigest()
            if req.revision is None:
                raise HTTPException(428, "Load the current content revision before saving")
            if req.revision != revision:
                raise HTTPException(409, "Skill changed since it was opened; reload before saving")
            atomic_write(skill_md, req.content.encode("utf-8"))
        return {"ok": True, "revision": hashlib.sha256(req.content.encode("utf-8")).hexdigest()}

    # ── projects ─────────────────────────────────────────────────────────

    @app.get("/api/projects")
    def list_projects() -> list[dict[str, Any]]:
        return registry.list_projects()

    @app.post("/api/projects")
    def add_project(req: ProjectRequest) -> dict[str, Any]:
        path = (root / Path(req.path).expanduser()).resolve()
        if not path.is_dir():
            raise HTTPException(status_code=400, detail=f"not a directory: {path}")
        project = registry.add_project(str(path))
        result = rescan_project(project["id"])
        return {**result, "project": registry.get_project(project["id"])}

    @app.post("/api/projects/{project_id}/rescan")
    def rescan_project(project_id: str) -> dict[str, Any]:
        project = registry.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="unknown project")
        if any(
            j["meta"].get("project_id") == project_id
            and j["status"] in ("running", "queued", "cancelling")
            for j in jobs.list(root)
        ):
            raise HTTPException(409, "Project scan is already running")
        slug = project_id.removeprefix("pj-")
        out = workspace_dir(root, "configs") / "scanned" / slug
        project.update(status="scanning", error=None)
        registry.save_project(project)
        try:
            job = submit_job(
                "scan",
                project["name"],
                f"{project['path']} → configs/scanned/{slug}/",
                {"type": "scan", "directory": project["path"], "out": str(out), "cwd": str(root)},
                meta={"project_id": project_id, "project_slug": slug},
            )
        except OSError as exc:
            project.update(status="failed", error=str(exc))
            registry.save_project(project)
            raise HTTPException(500, f"Could not start scan: {exc}") from exc
        return {"ok": True, "job": job.to_dict()}

    @app.delete("/api/projects/{project_id}")
    def delete_project(project_id: str) -> dict[str, Any]:
        if not registry.remove_project(project_id):
            raise HTTPException(status_code=404, detail="unknown project")
        return {"ok": True}

    # ── jobs ─────────────────────────────────────────────────────────────

    @app.get("/api/jobs")
    def list_jobs() -> list[dict[str, Any]]:
        return jobs.list(root)

    def require_job(job_id: str) -> dict[str, Any]:
        job = next((j for j in jobs.list(root) if j["id"] == job_id), None)
        if job is None:
            raise HTTPException(404, "Unknown job")
        return job

    @app.post("/api/jobs/{job_id}/cancel")
    def cancel_job(job_id: str) -> dict[str, Any]:
        require_job(job_id)
        if not jobs.cancel(job_id):
            raise HTTPException(409, "Job is no longer running")
        return {"ok": True}

    @app.post("/api/jobs/{job_id}/retry")
    def retry_job(job_id: str) -> dict[str, Any]:
        previous = require_job(job_id)
        if previous["type"] == "scan" and previous["meta"].get("project_id"):
            return rescan_project(previous["meta"]["project_id"])
        try:
            job = jobs.retry(job_id)
        except KeyError:
            raise HTTPException(409, "This historical job has no retry specification") from None
        return {"ok": True, "job": job.to_dict()}

    @app.get("/api/jobs/{job_id}/artifacts/{index}")
    def download_artifact(job_id: str, index: int) -> FileResponse:
        job = require_job(job_id)
        if index < 0 or index >= len(job["artifacts"]):
            raise HTTPException(404, "Unknown artifact")
        path = Path(job["artifacts"][index])
        if not path.is_file():
            raise HTTPException(
                404, "Artifact is a directory or no longer exists; use its local path"
            )
        return FileResponse(path, filename=path.name)

    # ── create ───────────────────────────────────────────────────────────

    @app.post("/api/sources/detect")
    def source_suggestion(entry: SourceEntry) -> dict[str, str]:
        """Suggest a source type and name without creating a job or contacting the source."""
        return detect_source(root, entry.input, entry.type)

    @app.post("/api/create")
    def create(req: CreateRequest) -> dict[str, Any]:
        if not req.entries:
            raise HTTPException(status_code=400, detail="at least one source is required")
        validate_targets(req.targets)
        suggested_name = ""
        for index, entry in enumerate(req.entries):
            entry.input = entry.input.strip()
            suggestion = detect_source(root, entry.input, entry.type)
            entry.type = suggestion["type"]
            if index == 0:
                suggested_name = suggestion["name"]
            if entry.type == "config" and len(req.entries) > 1:
                raise HTTPException(400, "Build a config on its own or combine individual sources.")
        allowed_agents = capabilities()["agents"]
        if req.flags.get("agent") and req.flags["agent"] not in allowed_agents:
            raise HTTPException(400, "Unsupported enhancement agent")
        for key, minimum, maximum in (
            ("workers", 1, 10),
            ("max_pages", 1, 1000000),
            ("chunk_tokens", 1, 1000000),
            ("chunk_overlap", 0, 1000000),
        ):
            if req.flags.get(key) not in (None, ""):
                try:
                    value = int(req.flags[key])
                except (ValueError, TypeError):
                    raise HTTPException(400, f"{key} must be an integer") from None
                if not minimum <= value <= maximum:
                    raise HTTPException(400, f"{key} must be between {minimum} and {maximum}")
        for key, choices in {
            "enhance_level": (0, 1, 2, 3),
            "preset": ("quick", "standard", "comprehensive"),
            "merge_mode": ("rule-based", "ai-enhanced", "claude-enhanced"),
        }.items():
            if req.flags.get(key) is not None and req.flags[key] not in choices:
                raise HTTPException(400, f"Unsupported {key}")
        if req.flags.get("rate_limit") not in (None, ""):
            import math

            try:
                rate = float(req.flags["rate_limit"])
                if not math.isfinite(rate) or rate < 0:
                    raise ValueError
            except (ValueError, TypeError):
                raise HTTPException(400, "rate_limit must be a finite nonnegative number") from None
        if req.flags.get("chunk_for_rag") and int(req.flags.get("chunk_overlap") or 50) >= int(
            req.flags.get("chunk_tokens") or 512
        ):
            raise HTTPException(400, "Chunk overlap must be smaller than chunk size")
        skips = req.flags.get("local_skips") or []
        if not isinstance(skips, list) or any(
            s
            not in {
                "--skip-api-reference",
                "--skip-dependency-graph",
                "--skip-patterns",
                "--skip-test-examples",
                "--skip-how-to-guides",
                "--skip-docs",
            }
            for s in skips
        ):
            raise HTTPException(400, "Unsupported local analysis option")
        if req.flags.get("fresh") and req.flags.get("resume"):
            raise HTTPException(400, "Choose either fresh or resume")
        name = req.name.strip() or suggested_name
        name = re.sub(r"[^a-zA-Z0-9_-]+", "-", name).strip("-").lower()
        if not name:
            raise HTTPException(status_code=400, detail="invalid skill name")
        settings = load_settings()
        spec = {
            "type": "create",
            "entries": [e.model_dump() for e in req.entries],
            "name": name,
            "targets": req.targets,
            "flags": {
                "agent": settings["default_agent"],
                **req.flags,
                "description": req.description,
            },
            "output_dir": str(workspace_dir(root, "output")),
            "configs_dir": str(workspace_dir(root, "configs")),
            "cwd": str(root),
        }
        job = submit_job(
            "create",
            name,
            f"{len(req.entries)} source{'s' if len(req.entries) != 1 else ''} · "
            f"{', '.join(req.targets) or 'Build only'}",
            spec,
        )
        return {"ok": True, "job": job.to_dict(), "name": name}

    # ── library ──────────────────────────────────────────────────────────

    @app.get("/api/library")
    def library() -> dict[str, Any]:
        from skill_seekers.services.source_manager import SourceManager

        manager = SourceManager()
        official_configs, official_online = fetch_official_configs()
        sources = [
            {
                "id": "official",
                "name": "official-registry",
                "repo": OFFICIAL_API_BASE,
                "kind": "official",
                "branch": "—",
                "configs": _official_cache.get("total", len(official_configs)),
                "lastFetch": "live" if official_online else "offline",
                "autoSync": True,
                "enabled": True,
                "connected": official_online,
            }
        ]
        for s in manager.list_sources():
            name = s.get("name", "")
            sources.append(
                {
                    "id": name,
                    "name": name,
                    "repo": s.get("git_url", ""),
                    "kind": "official"
                    if s.get("source_type") == "official"
                    or "skill-seekers-configs" in s.get("git_url", "")
                    else "custom",
                    "branch": s.get("branch", "main"),
                    "configs": 0,
                    "lastFetch": s.get("updated_at", s.get("created_at", "—")),
                    "autoSync": bool(s.get("auto_sync", False)),
                    "enabled": s.get("enabled", True),
                    "connected": True,
                }
            )
        entries = registry.list_config_entries(root)
        from skill_seekers.services.git_repo import GitConfigRepo

        cache = GitConfigRepo().cache_dir
        for source in sources:
            if source["id"] == "official":
                continue
            safe_name(source["id"])
            cached = registry.list_config_entries(root, cache / source["id"], source["id"])
            source["configs"] = len(cached)
            source["connected"] = (cache / source["id"]).is_dir()
            entries.extend(cached)
        skills = skills_payload()
        for entry in entries:
            stem = entry["name"].removesuffix(".json")
            entry["usedIn"] = [
                s["name"] for s in skills if s["name"] == stem or stem in s["source"]
            ]
            entry["fetched"] = True
        local_names = {e["name"] for e in entries if e["source"] == "official"}
        for cfg in official_configs:
            fname = f"{cfg.get('name', '')}.json"
            if not cfg.get("name") or fname in local_names:
                continue
            entries.append(
                {
                    "id": f"cfg-remote-{cfg['name']}",
                    "name": fname,
                    "path": "",
                    "framework": cfg.get("name", ""),
                    "origin": "synced",
                    "source": "official",
                    "version": "—",
                    "sources": cfg.get("type", ""),
                    "description": str(cfg.get("description") or "")[:140],
                    "status": "ready",
                    "usedIn": [],
                    "remote": True,
                    "fetched": False,
                    "category": cfg.get("category", ""),
                }
            )
        return {"sources": sources, "entries": entries, "workflows": registry.list_workflows()}

    @app.post("/api/library/official/fetch")
    def fetch_official(req: FetchOfficialRequest) -> dict[str, Any]:
        """Download a config from the official remote registry into configs/."""
        name = req.name.strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            raise HTTPException(status_code=400, detail="config name required")
        import httpx

        try:
            resp = httpx.get(f"{OFFICIAL_API_BASE}/api/download/{name}.json", timeout=15.0)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:  # noqa: BLE001 — surface as 502
            raise HTTPException(status_code=502, detail=f"registry fetch failed: {e}") from e
        if not isinstance(data, dict) or "sources" not in data:
            raise HTTPException(status_code=422, detail="remote file is not a unified config")
        dest_dir = workspace_dir(root, "configs")
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"{name}.json"
        with state_transaction():
            if dest.exists():
                raise FileExistsError(
                    f"{dest.name} already exists; preserve or rename the local config first"
                )
            atomic_write(dest, json.dumps(data, indent=2).encode("utf-8"))
            atomic_write(
                dest.with_name(f".{dest.name}.seeker-source.json"), b'{"source": "official"}'
            )
        registry.log_activity("scan", f"fetched {name}.json from official registry")
        return {"ok": True, "path": str(dest)}

    @app.post("/api/library/sources")
    def add_source(req: SourceRepoRequest) -> dict[str, Any]:
        from skill_seekers.services.source_manager import SourceManager

        manager = SourceManager()
        name = req.name.strip() or req.repo.rstrip("/").removesuffix(".git").split("/")[-1]
        safe_name(name)
        git_url = (
            req.repo if "://" in req.repo or req.repo.endswith(".git") else f"https://{req.repo}"
        )
        result = manager.add_source(name=name, git_url=git_url, branch=req.branch)
        job = submit_job(
            "fetch",
            f"fetch_config · {name}",
            f"git pull {git_url} ({req.branch})",
            {
                "type": "fetch",
                "name": name,
                "git_url": git_url,
                "branch": req.branch,
                "cwd": str(root),
            },
        )
        return {"ok": True, "source": result, "job": job.to_dict()}

    @app.delete("/api/library/sources/{name}")
    def remove_source(name: str) -> dict[str, Any]:
        from skill_seekers.services.source_manager import SourceManager

        ok = SourceManager().remove_source(name)
        if not ok:
            raise HTTPException(status_code=404, detail="unknown source")
        return {"ok": True}

    @app.post("/api/library/sources/{name}/fetch")
    def fetch_source(name: str) -> dict[str, Any]:
        from skill_seekers.services.source_manager import SourceManager

        safe_name(name)
        source = SourceManager().get_source(name)
        if not source:
            raise HTTPException(status_code=404, detail="unknown source")
        job = submit_job(
            "fetch",
            f"fetch_config · {name}",
            f"git pull {source.get('git_url')} ({source.get('branch', 'main')})",
            {
                "type": "fetch",
                "name": name,
                "git_url": source.get("git_url"),
                "branch": source.get("branch", "main"),
                "token_env": source.get("token_env"),
                "cwd": str(root),
            },
        )
        return {"ok": True, "job": job.to_dict()}

    @app.post("/api/library/build")
    def build_config(req: BuildRequest) -> dict[str, Any]:
        cfg_path = Path(req.config_path).resolve()
        if not cfg_path.is_file():
            raise HTTPException(status_code=404, detail="config not found")
        try:
            data = json.loads(cfg_path.read_text(encoding="utf-8"))
        except ValueError as e:
            raise HTTPException(status_code=400, detail=f"invalid JSON config: {e}") from e
        name = req.name.strip() or str(data.get("name") or cfg_path.stem)
        safe_name(name)
        job = submit_job(
            "create",
            f"build · {cfg_path.name}",
            f"skill-seekers create --config {cfg_path}",
            {
                "type": "create",
                "entries": [{"type": "config", "input": str(cfg_path)}],
                "name": name,
                "targets": [],
                "flags": {},
                "configs_dir": str(workspace_dir(root, "configs")),
                "cwd": str(root),
            },
        )
        return {"ok": True, "job": job.to_dict()}

    # ── marketplaces ─────────────────────────────────────────────────────

    @app.get("/api/marketplaces")
    def marketplaces() -> dict[str, Any]:
        from skill_seekers.services.marketplace_manager import MarketplaceManager

        manager = MarketplaceManager()
        markets = []
        skills: list[dict[str, Any]] = []
        for m in manager.list_marketplaces():
            market_id = m.get("name", "")
            repo_path = market.cache_path(m.get("git_url", ""), m.get("branch", "main"))
            status = market.cache_status(m.get("git_url", ""), m.get("branch", "main"))
            skills.extend(market.browse_marketplace(repo_path, market_id))
            markets.append(
                {
                    "id": market_id,
                    "name": market_id,
                    "repo": m.get("git_url", ""),
                    "type": m.get("type", "community"),
                    "skills": sum(1 for s in skills if s["market"] == market_id),
                    "lastSync": status.get("lastSync", "never"),
                    "connected": status.get("connected", False),
                    "error": status.get("error"),
                }
            )
        for s in skills:
            item = Path(s["path"])
            dest = workspace_dir(root, "configs" if s["kind"] == "config" else "output") / item.name
            s["installed"] = (
                dest.is_file() if s["kind"] == "config" else (dest / "SKILL.md").is_file()
            )
        return {"markets": markets, "skills": skills}

    @app.post("/api/marketplaces")
    def add_marketplace(req: MarketplaceRequest) -> dict[str, Any]:
        from skill_seekers.services.marketplace_manager import MarketplaceManager

        name = req.name.strip() or req.repo.rstrip("/").removesuffix(".git").split("/")[-1]
        safe_name(name)
        git_url = (
            req.repo if "://" in req.repo or req.repo.endswith(".git") else f"https://{req.repo}"
        )
        result = MarketplaceManager().add_marketplace(name=name, git_url=git_url, branch=req.branch)
        registry.log_activity("scan", f"marketplace {name} registered")
        job = submit_job(
            "market-sync",
            name,
            f"Sync {name}",
            {"type": "market-sync", "git_url": git_url, "branch": req.branch},
        )
        return {"ok": True, "marketplace": result, "job": job.to_dict()}

    @app.post("/api/marketplaces/sync")
    def sync_marketplaces() -> dict[str, Any]:
        from skill_seekers.services.marketplace_manager import MarketplaceManager

        accepted = []
        for m in MarketplaceManager().list_marketplaces():
            if any(
                j["type"] == "market-sync"
                and j["label"] == m["name"]
                and j["status"] in ("running", "queued", "cancelling")
                for j in jobs.list(root)
            ):
                continue
            job = submit_job(
                "market-sync",
                m["name"],
                f"Sync {m['name']}",
                {"type": "market-sync", "git_url": m["git_url"], "branch": m.get("branch", "main")},
            )
            accepted.append(job.to_dict())
        return {"ok": True, "jobs": accepted}

    @app.delete("/api/marketplaces/{name}")
    def remove_marketplace(name: str) -> dict[str, Any]:
        from skill_seekers.services.marketplace_manager import MarketplaceManager

        if not MarketplaceManager().remove_marketplace(name):
            raise HTTPException(status_code=404, detail="unknown marketplace")
        return {"ok": True}

    @app.post("/api/marketplaces/install")
    def install_from_marketplace(req: InstallRequest) -> dict[str, Any]:
        from .clis import get_cli_specs

        item_path = Path(req.path).resolve()
        known = {Path(s["path"]).resolve(): s for s in marketplaces()["skills"]}
        if item_path not in known or known[item_path]["kind"] != req.kind:
            raise HTTPException(status_code=404, detail="item not found in marketplace cache")
        if set(req.clis) - {s.id for s in get_cli_specs()}:
            raise HTTPException(400, "Unsupported installation target")
        dest = workspace_dir(root, "configs" if req.kind == "config" else "output") / item_path.name
        if dest.exists() and (req.kind != "config" or not req.replace):
            raise FileExistsError(f"{dest} already exists; archive or rename it first")
        job = submit_job(
            "install",
            item_path.name,
            f"Install to {', '.join(req.clis) or 'workspace'}",
            {
                "type": "install",
                "path": str(item_path),
                "kind": req.kind,
                "clis": req.clis,
                "replace": req.replace,
            },
        )
        return {"ok": True, "job": job.to_dict()}

    @app.post("/api/marketplaces/publish")
    def publish_to_marketplace(req: PublishRequest) -> dict[str, Any]:
        skill_dir = skill_dir_for(req.skill_name)
        job = submit_job(
            "publish",
            f"{req.skill_name} → {req.marketplace}",
            "publish_to_marketplace",
            {
                "type": "publish",
                "skill_dir": str(skill_dir),
                "marketplace": req.marketplace,
                "category": req.category,
                "cwd": str(root),
            },
        )
        return {"ok": True, "job": job.to_dict()}

    # ── MCP tools ────────────────────────────────────────────────────────

    @app.get("/api/mcp/tools")
    def mcp_tools() -> dict[str, Any]:
        return {"tools": MCP_TOOLS, "count": len(MCP_TOOLS)}

    @app.get("/api/mcp/status")
    def mcp_status() -> dict[str, Any]:
        return probe_mcp_status()

    # ── settings ─────────────────────────────────────────────────────────

    @app.get("/api/settings")
    def settings() -> dict[str, Any]:
        from skill_seekers.cli.config_manager import ConfigManager

        manager = ConfigManager()
        keys = []
        for env_name, provider in API_KEY_PROVIDERS.items():
            is_set = bool(os.environ.get(env_name)) or bool(
                manager.get_github_token()
                if provider == "github"
                else manager.get_api_key(provider)
            )
            keys.append({"name": env_name, "set": is_set})
        return {
            "clis": cached_detect_clis(),
            "keys": keys,
            "defaults": load_settings(),
            "root": str(root),
            "capabilities": capabilities(),
        }

    @app.put("/api/settings/keys")
    def set_key(req: KeyRequest) -> dict[str, Any]:
        from skill_seekers.cli.config_manager import ConfigManager

        provider = API_KEY_PROVIDERS.get(req.name)
        if not provider:
            raise HTTPException(status_code=400, detail=f"unknown key: {req.name}")
        if provider == "github":
            # Persist without hijacking an existing default profile; a fresh
            # config still adopts this one via ConfigManager's fallback.
            ConfigManager().add_github_profile("seeker-ui", req.value, set_as_default=False)
        else:
            ConfigManager().set_api_key(provider, req.value)
        os.environ[req.name] = req.value
        return {"ok": True}

    @app.put("/api/settings/defaults")
    def set_defaults(req: DefaultsRequest) -> dict[str, Any]:
        allowed = {"default_agent", "output_dir", "configs_dir"}
        if set(req.settings) - allowed:
            raise HTTPException(400, "Unsupported settings")
        if any(not isinstance(v, str) or not v.strip() for v in req.settings.values()):
            raise HTTPException(400, "Settings must be nonempty strings")
        if (
            "default_agent" in req.settings
            and req.settings["default_agent"] not in capabilities()["agents"]
        ):
            raise HTTPException(400, "Unsupported enhancement agent")
        with state_transaction():
            current = load_settings()
            current.update(req.settings)
            save_settings(current)
        return {"ok": True, "defaults": current}

    @app.post("/api/settings/reprobe")
    def reprobe() -> dict[str, Any]:
        from .clis import invalidate_installed_cache

        _cli_cache["at"] = 0.0
        invalidate_installed_cache()
        return {"ok": True, "clis": cached_detect_clis()}

    # ── SPA static serving ───────────────────────────────────────────────

    if DIST_DIR.is_dir():
        if (DIST_DIR / "assets").is_dir():
            app.mount("/assets", StaticFiles(directory=DIST_DIR / "assets"), name="assets")

        # An unmatched path under "api/" must 404 regardless of HTTP verb.
        # Without this, a non-GET request to an unknown API path (e.g. after
        # ".." normalization collapses a path-traversal attempt) would match
        # the GET-only SPA route below by path template and get Starlette's
        # generic 405 Method Not Allowed instead of a proper 404 — but only
        # when a dist exists, so scope this narrowly to "/api/*" rather than
        # widening the SPA route's methods (which would also change non-GET
        # semantics for legitimate frontend routes).
        @app.api_route("/api/{full_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
        def api_not_found(full_path: str) -> None:  # noqa: ARG001 — required by FastAPI's path template
            raise HTTPException(404, "Not found")

        @app.get("/{full_path:path}")
        def spa(full_path: str) -> FileResponse:
            candidate = (DIST_DIR / full_path).resolve()
            if not candidate.is_relative_to(DIST_DIR.resolve()) or full_path.startswith("api/"):
                raise HTTPException(404, "Not found")
            if full_path and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(DIST_DIR / "index.html")

    return app


app = create_app()
