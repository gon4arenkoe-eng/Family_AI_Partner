import re
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.session import get_db
from app.domains.action.action_pipeline import ActionBlockedError
from app.domains.action.interactive import (
    InteractiveActionError,
    propose_interactive_computer_intents,
    pending_interactive_plan,
    confirm_interactive_plan,
    cancel_interactive_plan,
)
from app.domains.action.voice_intent import parse_computer_intents
from app.domains.goals.models import WorkStatus
from app.domains.identity.service import ActorHeader, require_owner, resolve_actor

from .ai_provider import provider_status
from .device_gateway import call_agent, device_status
from .service import (
    chat_history,
    clear_chat_history,
    complete_task,
    conversational_reply,
    display_name_for,
    observe_camera_frame,
    overview,
    quick_task,
    recent_action_rows,
    recent_decision_rows,
    recent_memory_rows,
    remember_text,
    store_attachment,
    task_ids_by_title,
    task_rows,
    update_profile,
)

router = APIRouter(prefix="/app", tags=["app"])
DbSession = Annotated[AsyncSession, Depends(get_db)]
_TASK_TITLE_MAX_LENGTH = 255
_TASK_COMMAND = re.compile(
    r"(?:фима(?:\s*,\s*|\s+))?"
    r"(?:(?:добавь|запиши|создай)\s+(?:дело|задачу)|задача)"
    r"(?=$|[\s:])\s*:?\s*(?P<title>.*)",
    re.IGNORECASE | re.DOTALL,
)
_TASK_COMPLETE_COMMAND = re.compile(
    r"(?:фима(?:\s*,\s*|\s+))?"
    r"(?:выполнил(?:а)?\s+(?:дело|задачу)|заверши\s+(?:дело|задачу)"
    r"|отметь\s+(?:(?:дело|задачу)\s+)?выполненн(?:ым|ой))"
    r"(?=$|[\s:])\s*:?\s*(?P<title>.*)",
    re.IGNORECASE | re.DOTALL,
)


def _phase6_device_route_gone():
    raise HTTPException(
        status_code=410,
        detail="Direct device writes are disabled; create and execute a Phase 6 device action.",
    )


class QuickTaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=_TASK_TITLE_MAX_LENGTH)


class AssistantMessage(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    attachment_ids: list[uuid.UUID] = Field(default_factory=list, max_length=8)
    input_mode: str = Field(default="text", pattern="^(text|voice)$")
    camera_image_base64: str | None = Field(default=None, max_length=2_800_000)
    camera_frames_base64: list[Annotated[str, Field(max_length=1_400_000)]] = Field(default_factory=list, max_length=5)


class CameraObservationRequest(BaseModel):
    prompt: str = Field(default="Кратко опиши, что изменилось в кадре.", min_length=1, max_length=1000)
    camera_image_base64: str = Field(min_length=1, max_length=2_800_000)


class ProfileUpdate(BaseModel):
    display_name: str = Field(min_length=1, max_length=80)


class AttachmentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    media_type: str = Field(default="application/octet-stream", max_length=160)
    content_base64: str = Field(min_length=1, max_length=3_000_000)


class DevicePathRequest(BaseModel):
    path: str = Field(min_length=1, max_length=4096)


class DeviceWriteRequest(DevicePathRequest):
    content: str = Field(max_length=1_000_000)
    approved: bool = False


class DeviceOperationRequest(BaseModel):
    operation: str = Field(min_length=1, max_length=80)

class DeviceShellRequest(BaseModel):
    command: str = Field(min_length=1, max_length=20000)
    cwd: str | None = Field(default=None, max_length=4096)
    timeout: int = Field(default=60, ge=1, le=600)
    approved: bool = False

class DeviceLaunchRequest(BaseModel):
    target: str = Field(min_length=1, max_length=2048)
    args: list[str] = Field(default_factory=list, max_length=32)
    approved: bool = False

class DeviceUrlRequest(BaseModel):
    url: str = Field(min_length=1, max_length=4096)
    approved: bool = False

class DeviceMouseRequest(BaseModel):
    action: str = Field(min_length=1, max_length=40)
    x: int | None = None
    y: int | None = None
    button: str = Field(default="left", max_length=16)
    scroll: int = 0
    approved: bool = False

class DeviceKeyboardRequest(BaseModel):
    text: str | None = Field(default=None, max_length=20000)
    keys: list[str] | None = Field(default=None, max_length=8)
    approved: bool = False


@router.get("/overview")
async def get_overview(db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    return await overview(db, actor)


@router.get("/ai/status")
async def get_ai_status():
    return provider_status()


@router.post("/assistant/camera/observe")
async def observe_camera(
    body: CameraObservationRequest,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    require_owner(actor)
    try:
        return await observe_camera_frame(body.prompt, body.camera_image_base64)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        detail = str(exc).strip() or exc.__class__.__name__
        raise HTTPException(status_code=502, detail=f"Camera provider error: {detail}") from exc


@router.get("/device/status")
async def get_device_status(
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    require_owner(actor)
    status = device_status()
    if not status["configured"]:
        return {**status, "online": False}
    try:
        health = await call_agent("GET", "/health")
        return {**status, "online": health.get("status") == "ok", "agent": health}
    except (RuntimeError, ValueError) as exc:
        return {**status, "online": False, "error": str(exc)}


@router.get("/device/system")
async def get_device_system(
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    require_owner(actor)
    try:
        return await call_agent("GET", "/v1/system", actor_id=str(actor.id))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/device/files/list")
async def device_files_list(
    body: DevicePathRequest,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    require_owner(actor)
    try:
        return await call_agent("POST", "/v1/files/list", {"path": body.path}, actor_id=str(actor.id))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/device/files/read")
async def device_files_read(
    body: DevicePathRequest,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    require_owner(actor)
    try:
        return await call_agent("POST", "/v1/files/read", {"path": body.path}, actor_id=str(actor.id))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/device/files/write")
async def device_files_write(
    body: DeviceWriteRequest,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    await resolve_actor(db, actor_header)
    _phase6_device_route_gone()


@router.post("/device/read-only-operation")
async def device_read_only_operation(
    body: DeviceOperationRequest,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    await resolve_actor(db, actor_header)
    _phase6_device_route_gone()



@router.get("/device/screen")
async def device_screen(db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    require_owner(actor)
    try:
        return await call_agent("GET", "/v1/screen", actor_id=str(actor.id))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

@router.post("/device/shell")
async def device_shell(body: DeviceShellRequest, db: DbSession, actor_header: ActorHeader = None):
    await resolve_actor(db, actor_header)
    _phase6_device_route_gone()

@router.post("/device/apps/launch")
async def device_launch(body: DeviceLaunchRequest, db: DbSession, actor_header: ActorHeader = None):
    await resolve_actor(db, actor_header)
    _phase6_device_route_gone()

@router.post("/device/browser/open")
async def device_browser_open(body: DeviceUrlRequest, db: DbSession, actor_header: ActorHeader = None):
    await resolve_actor(db, actor_header)
    _phase6_device_route_gone()

@router.post("/device/mouse")
async def device_mouse(body: DeviceMouseRequest, db: DbSession, actor_header: ActorHeader = None):
    await resolve_actor(db, actor_header)
    _phase6_device_route_gone()

@router.post("/device/keyboard")
async def device_keyboard(body: DeviceKeyboardRequest, db: DbSession, actor_header: ActorHeader = None):
    await resolve_actor(db, actor_header)
    _phase6_device_route_gone()


@router.put("/profile")
async def put_profile(body: ProfileUpdate, db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    member = await update_profile(db, actor, display_name=body.display_name)
    return {
        "id": str(member.id),
        "display_name": display_name_for(member),
        "role": member.role.value,
    }


@router.get("/tasks")
async def get_tasks(db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    rows = await task_rows(db, actor.id)
    return [
        {
            "id": str(item.id), "title": item.title, "status": item.status,
            "deadline": item.deadline.isoformat() if item.deadline else None,
            "created_at": item.created_at.isoformat() if item.created_at else None,
        }
        for item in rows
    ]


@router.post("/tasks")
async def create_quick_task(body: QuickTaskCreate, db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    task = await quick_task(db, actor, body.title)
    return {"id": str(task.id), "title": task.title, "status": task.status}


async def _finish_owned_task(db: AsyncSession, owner_id: uuid.UUID, task_id: uuid.UUID):
    task, changed = await complete_task(db, owner_id, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Дело не найдено.")
    if task.status != WorkStatus.DONE.value:
        raise HTTPException(status_code=409, detail="Завершить можно только активное дело.")
    return {
        "kind": "task_completed" if changed else "task_already_completed",
        "message": (
            f"Отметил дело «{task.title}» выполненным."
            if changed else f"Дело «{task.title}» уже выполнено."
        ),
        "data": {"id": str(task.id), "status": task.status},
    }


@router.post("/tasks/{task_id}/complete")
async def finish_task(task_id: uuid.UUID, db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    return await _finish_owned_task(db, actor.id, task_id)


@router.get("/memory")
async def get_memory(db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    rows = await recent_memory_rows(db, actor.id, 30)
    return [
        {
            "id": str(item.id), "type": item.memory_type.value,
            "content": item.content, "privacy_domain": item.privacy_domain,
            "created_at": item.created_at.isoformat() if item.created_at else None,
        }
        for item in rows
    ]


@router.get("/decisions")
async def get_decisions(db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    rows = await recent_decision_rows(db, actor.id, 30)
    return [
        {
            "id": str(item.id), "recommendation": item.chosen_option,
            "reasoning": item.reasoning_summary, "confidence": item.confidence,
            "uncertainty": item.key_uncertainty, "fallback": item.fallback_option,
            "created_at": item.created_at.isoformat() if item.created_at else None,
        }
        for item in rows
    ]


@router.get("/actions")
async def get_actions(db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    rows = await recent_action_rows(db, actor.id, 30)
    return [
        {
            "id": str(item.id), "capability": item.capability,
            "category": item.category, "status": item.status, "result": item.result_json,
        }
        for item in rows
    ]


@router.get("/assistant/history")
async def get_history(db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    rows = await chat_history(db, actor.id, 80)
    return [
        {
            "id": str(item.id), "role": item.role, "content": item.content,
            "kind": item.kind, "metadata": item.metadata_json,
            "created_at": item.created_at.isoformat() if item.created_at else None,
        }
        for item in rows
    ]


@router.delete("/assistant/history")
async def delete_history(db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    await clear_chat_history(db, actor.id)
    return {"status": "cleared"}


@router.post("/attachments")
async def upload_attachment(
    body: AttachmentCreate,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    try:
        row = await store_attachment(
            db, actor, name=body.name, media_type=body.media_type,
            content_base64=body.content_base64,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "id": str(row.id), "name": row.name, "media_type": row.media_type,
        "size_bytes": row.size_bytes, "text_extracted": row.content_text is not None,
    }


def _interactive_action_result(result: dict) -> dict:
    if result["status"] == "completed":
        count = len(result.get("completed") or [])
        return {"kind": "action_executed", "message": f"Выполнено и проверено действий: {count}.", "data": result}
    return {"kind": "action_failed", "message": f"План остановлен: {result['status']}.", "data": result}


@router.post("/assistant/actions/{plan_id}/confirm")
async def confirm_assistant_action(plan_id: uuid.UUID, db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    try:
        result = await confirm_interactive_plan(db, actor=actor, plan_id=plan_id)
        return _interactive_action_result(result)
    except InteractiveActionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ActionBlockedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post("/assistant/actions/{plan_id}/cancel")
async def cancel_assistant_action(plan_id: uuid.UUID, db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    try:
        return await cancel_interactive_plan(db, actor=actor, plan_id=plan_id)
    except InteractiveActionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/assistant/message")
async def assistant_message(
    body: AssistantMessage,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    raw = body.message.strip()
    lowered = raw.lower()

    # Voice and keyboard share one server-side action state machine.
    # An imperative creates a plan; it is NEVER proof of confirmation.
    normalized = raw.casefold().replace("ё", "е").strip().strip(".!? ")
    if normalized.startswith(("фима ", "фима, ")):
        normalized = normalized[5:].lstrip(" ,")
    if normalized in {"подтверждаю", "да, подтверждаю", "выполняй", "выполни план"}:
        try:
            pending = await pending_interactive_plan(db, actor=actor)
            if pending is None:
                return {"kind": "no_pending_action", "message": "Нет команды, ожидающей подтверждения.", "data": None}
            result = await confirm_interactive_plan(db, actor=actor, plan_id=pending.id)
            return _interactive_action_result(result)
        except InteractiveActionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
    if normalized in {"отмена", "отмени действие", "отмени план", "не подтверждаю"}:
        try:
            pending = await pending_interactive_plan(db, actor=actor)
            if pending is None:
                return {"kind": "no_pending_action", "message": "Нет команды для отмены.", "data": None}
            result = await cancel_interactive_plan(db, actor=actor, plan_id=pending.id)
            return {"kind": "action_cancelled", "message": "Действие отменено.", "data": result}
        except InteractiveActionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    task_command = _TASK_COMMAND.fullmatch(raw)
    if task_command is not None:
        title = task_command["title"].strip()
        if not title:
            return {
                "kind": "task_title_required",
                "message": "Напишите название дела. Например, «Добавь дело: позвонить врачу».",
                "data": None,
            }
        if len(title) > _TASK_TITLE_MAX_LENGTH:
            raise HTTPException(
                status_code=422,
                detail=f"Название дела должно быть не длиннее {_TASK_TITLE_MAX_LENGTH} символов.",
            )
        task = await quick_task(db, actor, title)
        return {
            "kind": "task_created",
            "message": f"Добавил в дела «{task.title}».",
            "data": {"id": str(task.id), "status": task.status},
        }

    finish_command = _TASK_COMPLETE_COMMAND.fullmatch(raw)
    if finish_command is not None:
        title = finish_command["title"].strip()
        if title.startswith("«") and title.endswith("»"):
            title = title[1:-1].strip()
        if not title:
            return {
                "kind": "task_title_required",
                "message": "Какое дело завершить? Например, «Выполнил дело: позвонить врачу».",
                "data": None,
            }
        if len(title) > _TASK_TITLE_MAX_LENGTH:
            raise HTTPException(
                status_code=422,
                detail=f"Название дела должно быть не длиннее {_TASK_TITLE_MAX_LENGTH} символов.",
            )
        task_ids = await task_ids_by_title(db, actor.id, title)
        if not task_ids:
            return {
                "kind": "task_not_found",
                "message": f"Дело «{title}» не найдено. Напишите «Покажи дела», чтобы увидеть список.",
                "data": None,
            }
        if len(task_ids) > 1:
            return {
                "kind": "task_ambiguous",
                "message": f"Есть несколько дел «{title}». Выберите нужное в разделе «Дела».",
                "data": None,
            }
        return await _finish_owned_task(db, actor.id, task_ids[0])

    intents = parse_computer_intents(raw)
    if intents is not None:
        try:
            proposal = await propose_interactive_computer_intents(db, actor=actor, intents=intents)
        except InteractiveActionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return {
            "kind": "action_proposed",
            "message": (
                "План: " + "; ".join(proposal["labels"]) + ". "
                "Для выполнения скажите «Фима, подтверждаю» или нажмите подтверждение в приложении. "
                "Для отмены скажите «Фима, отмена»."
            ),
            "data": proposal,
        }

    for prefix in ("запомни ", "запомни, "):
        if lowered.startswith(prefix):
            text = raw[len(prefix):].strip()
            memory = await remember_text(db, actor, text)
            return {
                "kind": "memory_saved",
                "message": "Запомнил это в вашей личной памяти.",
                "data": {"id": str(memory.id)},
            }

    if "что важно" in lowered or "самое важное" in lowered:
        data = await overview(db, actor)
        top = data["top_priority"]
        if top is None:
            return {"kind": "priority", "message": "Активных задач для ранжирования пока нет.", "data": None}
        return {
            "kind": "priority",
            "message": f"Сейчас приоритет: «{top['title']}». {top['rationale']}",
            "data": top,
        }

    if "мои задачи" in lowered or normalized in {"задачи", "дела", "мои дела", "покажи дела", "покажи мои дела"}:
        active = await task_rows(db, actor.id, 10, status=WorkStatus.ACTIVE)
        if not active:
            return {"kind": "tasks", "message": "Активных задач пока нет.", "data": []}
        titles = " · ".join(item.title for item in active[:5])
        return {
            "kind": "tasks",
            "message": f"Ваши активные дела: {titles}",
            "data": [{"id": str(item.id), "title": item.title} for item in active[:10]],
        }

    try:
        return await conversational_reply(
            db, actor, raw, body.attachment_ids, body.input_mode,
            camera_image_base64=body.camera_image_base64,
            camera_frames_base64=body.camera_frames_base64,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        detail = str(exc).strip() or exc.__class__.__name__
        raise HTTPException(status_code=502, detail=f"AI provider error: {detail}") from exc
