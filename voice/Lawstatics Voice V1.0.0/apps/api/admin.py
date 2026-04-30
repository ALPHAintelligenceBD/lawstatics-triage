"""Tenant-facing config APIs stay together because admins edit the system as one policy surface."""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter

from .db import get_repository


router = APIRouter(prefix="/v1/tenants", tags=["admin"])


@router.get("/{tenant_id}/config")
def get_config(tenant_id: str) -> dict:
    config = get_repository().get_tenant_config(tenant_id)
    return asdict(config)


@router.put("/{tenant_id}/config")
def update_config(tenant_id: str, payload: dict) -> dict:
    config = get_repository().update_tenant_config(tenant_id, payload)
    return asdict(config)


@router.get("/{tenant_id}/rules")
def get_rules(tenant_id: str) -> dict:
    config = get_repository().get_tenant_config(tenant_id)
    return {
        "escalation_keywords": config.escalation_keywords,
        "severe_injury_keywords": config.severe_injury_keywords,
    }


@router.put("/{tenant_id}/rules")
def update_rules(tenant_id: str, payload: dict) -> dict:
    config = get_repository().update_tenant_config(tenant_id, payload)
    return {
        "escalation_keywords": config.escalation_keywords,
        "severe_injury_keywords": config.severe_injury_keywords,
    }


@router.get("/{tenant_id}/questions")
def get_questions(tenant_id: str) -> dict:
    config = get_repository().get_tenant_config(tenant_id)
    return {"question_policy": config.question_policy}


@router.put("/{tenant_id}/questions")
def update_questions(tenant_id: str, payload: dict) -> dict:
    config = get_repository().update_tenant_config(tenant_id, payload)
    return {"question_policy": config.question_policy}
