"""Đăng ký các gói tin Socket thời gian thực cho Coi thi (6.3-6.5) & Sinh viên (7.2-7.5)."""
import asyncio
import logging
from typing import Any

from server.database.db import session_scope
from server.services import exam_service
from server.socket_server.connection import ClientConnection
from server.socket_server.connection_manager import socket_manager
from server.socket_server.protocol import make_packet

logger = logging.getLogger("socket_exam")


async def push_to_users(user_ids: list[int], ptype: str, data: dict[str, Any]) -> None:
    pkt = make_packet(ptype, data)
    for uid in user_ids:
        await socket_manager.send_to_user(uid, pkt)


async def push_to_proctor(proctor_id: int | None, ptype: str, data: dict[str, Any]) -> None:
    pkt = make_packet(ptype, data)
    if proctor_id:
        await socket_manager.send_to_user(proctor_id, pkt)
    else:
        await socket_manager.broadcast(pkt, role_code="COITHI")


def push_to_users_threadsafe(user_ids: list[int], ptype: str, data: dict[str, Any]) -> None:
    if user_ids:
        socket_manager.run_threadsafe(push_to_users(user_ids, ptype, data))


def push_to_proctor_threadsafe(proctor_id: int | None, ptype: str, data: dict[str, Any]) -> None:
    socket_manager.run_threadsafe(push_to_proctor(proctor_id, ptype, data))


def _handle_join_room_sync(user_id: int, exam_session_id: int) -> dict[str, Any]:
    with session_scope() as db:
        return exam_service.join_waiting_room(db, exam_session_id, user_id)


def _handle_autosave_sync(user_id: int, data: dict[str, Any]) -> dict[str, Any]:
    with session_scope() as db:
        return exam_service.autosave_answer(
            db,
            exam_session_id=int(data["exam_session_id"]),
            student_id=user_id,
            question_id=int(data["question_id"]),
            selected_answer=data.get("selected_answer"),
            is_flagged=bool(data.get("is_flagged", False)),
            action_type=str(data.get("action_type", "AUTOSAVE")),
        )


def _handle_reconnect_req_sync(user_id: int, data: dict[str, Any]) -> dict[str, Any]:
    with session_scope() as db:
        return exam_service.request_reconnect(
            db,
            exam_session_id=int(data["exam_session_id"]),
            student_id=user_id,
            reason=str(data.get("reason") or "Mất kết nối mạng đột ngột"),
        )


def _handle_disconnect_sync(user_id: int) -> list[dict[str, Any]]:
    with session_scope() as db:
        return exam_service.mark_student_disconnected(db, user_id)


def register_exam_socket_handlers() -> None:
    """Đăng ký toàn bộ handler gói tin thi trực tuyến lên socket_manager."""

    @socket_manager.register_handler("exam.join_room")
    async def on_join_room(conn: ClientConnection, packet: dict) -> None:
        if not conn.user_id:
            return
        exam_session_id = packet.get("data", {}).get("exam_session_id")
        if not exam_session_id:
            return
        result = await asyncio.to_thread(_handle_join_room_sync, conn.user_id, int(exam_session_id))
        await conn.send(make_packet("exam.joined_room", result, packet.get("id")))
        proctor_id = result["session"].get("proctor_id")
        await push_to_proctor(
            proctor_id,
            "proctor.candidate_update",
            {"exam_session_id": int(exam_session_id), "candidate": result["candidate"]},
        )

    @socket_manager.register_handler("exam.autosave")
    async def on_autosave(conn: ClientConnection, packet: dict) -> None:
        if not conn.user_id:
            return
        data = packet.get("data") or {}
        result = await asyncio.to_thread(_handle_autosave_sync, conn.user_id, data)
        await conn.send(
            make_packet(
                "exam.autosave_ack",
                {
                    "question_id": result["question_id"],
                    "answered_count": result["answered_count"],
                    "total_questions": result["total_questions"],
                    "saved_at": result["saved_at"],
                },
                packet.get("id"),
            )
        )
        await push_to_proctor(
            result.get("proctor_id"),
            "proctor.candidate_update",
            {"exam_session_id": int(data["exam_session_id"]), "candidate": result["candidate"]},
        )

    @socket_manager.register_handler("exam.request_reconnect")
    async def on_request_reconnect(conn: ClientConnection, packet: dict) -> None:
        if not conn.user_id:
            return
        data = packet.get("data") or {}
        result = await asyncio.to_thread(_handle_reconnect_req_sync, conn.user_id, data)
        await conn.send(make_packet("exam.reconnect_pending", result, packet.get("id")))
        await push_to_proctor(
            result.get("proctor_id"),
            "proctor.reconnect_requested",
            result,
        )

    async def on_client_disconnect(conn: ClientConnection) -> None:
        if not conn.user_id or conn.role_code != "SINHVIEN":
            return
        alerts = await asyncio.to_thread(_handle_disconnect_sync, conn.user_id)
        for alert in alerts:
            await push_to_proctor(
                alert.get("proctor_id"),
                "proctor.candidate_alert",
                {
                    "exam_session_id": alert["exam_session_id"],
                    "candidate": alert["candidate"],
                    "message": f"Thí sinh {alert['candidate']['username']} bị mất kết nối mạng!",
                },
            )

    socket_manager.add_listener("disconnect", on_client_disconnect)
    logger.info("Đã đăng ký các Socket handler cho phân hệ Thi & Giám sát trực tuyến.")
