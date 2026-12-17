"""Phase 1 API router composition."""

from fastapi import APIRouter

from app.api.health import router as health_router

api_router = APIRouter(prefix="/api")
from app.api.missions import router as missions_router
api_router.include_router(health_router)
api_router.include_router(missions_router)


from fastapi import Request


@api_router.get("/capabilities")
def capabilities(request: Request) -> dict:
    settings = request.app.state.settings
    registry = request.app.state.runner.service.tool_registry
    return dict(max_files=settings.max_mission_input_files, max_mb=settings.max_input_file_size_mb,
                total_mb=settings.max_mission_input_size_mb,
                tools=[dict(id=t.tool_id,category=t.category.value,roles=sorted(r.value for r in t.roles))
                       for t in registry.list() if t.available])
