import asyncio
import os
import random
from decimal import Decimal, InvalidOperation
from typing import List

import httpx
from fastapi import FastAPI
from pydantic import BaseModel, Field


class ServiceItem(BaseModel):
    soil_id: int
    resistance: float
    depth: float


class SimulationRequest(BaseModel):
    foundation_id: int
    required_load: str = Field(default='')
    services: List[ServiceItem]
    callback_url: str
    token: str


app = FastAPI(title='Foundation Async Simulator', version='1.0.0')


def calculate_piles_count(required_load: str, services: List[ServiceItem]) -> int:
    try:
        load = Decimal(required_load)
    except (InvalidOperation, TypeError):
        return 0

    if load <= 0 or not services:
        return 0

    total_weighted = Decimal('0')
    total_depth = Decimal('0')
    for item in services:
        depth = Decimal(str(item.depth))
        resistance = Decimal(str(item.resistance))
        if depth <= 0:
            continue
        total_weighted += resistance * depth
        total_depth += depth

    if total_depth <= 0:
        return 0

    avg_resistance = total_weighted / total_depth
    if avg_resistance <= 0:
        return 0

    return int(load / avg_resistance)


async def send_result_to_main_service(request_data: SimulationRequest) -> None:
    delay_seconds = random.randint(5, 10)
    await asyncio.sleep(delay_seconds)

    piles_count = calculate_piles_count(request_data.required_load, request_data.services)
    payload = {
        'foundation_id': request_data.foundation_id,
        'piles_count': piles_count,
    }

    main_service_base = os.getenv('MAIN_API_URL', 'http://localhost:8000').rstrip('/')
    verify_ssl = os.getenv('MAIN_API_VERIFY_SSL', 'false').lower() == 'true'
    callback_url = request_data.callback_url
    if callback_url.startswith('/'):
        callback_url = f'{main_service_base}{callback_url}'

    async with httpx.AsyncClient(timeout=10, verify=verify_ssl) as client:
        await client.post(
            callback_url,
            json=payload,
            headers={'X-Service-Token': request_data.token},
        )


@app.post('/simulate')
async def simulate(request_data: SimulationRequest):
    asyncio.create_task(send_result_to_main_service(request_data))
    return {
        'accepted': True,
        'foundation_id': request_data.foundation_id,
        'status': 'queued',
    }
