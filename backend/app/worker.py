"""Background worker: polls every tenant's open NDR feed. Shares the DB rate budget with the API.

    python -m app.worker            # loop forever (interval from --interval, default 300 s)
    python -m app.worker --once     # one poll per tenant, print stats, exit
"""
from __future__ import annotations

import argparse
import asyncio
import logging
from dataclasses import asdict

from sqlalchemy import select

from app.config import get_settings
from app.ingest import PollStats
from app.models import Tenant
from app.observability import configure_logging
from app.secrets import MissingSecret
from app.services import Services, build_services
from app.tms.errors import TMSAuthError

logger = logging.getLogger("recoverai.worker")


async def poll_all(svc: Services, tenant_names: list[str] | None = None) -> dict[str, PollStats | str]:
    async with svc.sessionmaker() as session:
        query = select(Tenant).order_by(Tenant.name)
        if tenant_names:
            query = query.where(Tenant.name.in_(tenant_names))
        tenants = (await session.execute(query)).scalars().all()
    results: dict[str, PollStats | str] = {}
    for tenant in tenants:
        try:
            async with svc.tms_client(tenant) as client:
                results[tenant.name] = await svc.ingestion.poll(tenant, client)
        except MissingSecret:
            results[tenant.name] = "missing_key"
            logger.warning("tenant %s skipped: key not configured", tenant.id[:8])
        except TMSAuthError:
            results[tenant.name] = "auth_failed"
    return results


async def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--interval", type=float, default=300.0)
    parser.add_argument("--tenant", action="append")
    args = parser.parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log_level)
    svc = build_services(settings)
    try:
        while True:
            try:
                results = await poll_all(svc, args.tenant)
            except Exception as exc:  # noqa: BLE001 - keep the loop alive; never log details
                if args.once:
                    raise
                logger.error("poll cycle failed: %s", type(exc).__name__)
                await asyncio.sleep(min(args.interval, 30.0))
                continue
            for name, stats in results.items():
                summary = asdict(stats) if isinstance(stats, PollStats) else stats
                if args.once:
                    print(name, summary)
                else:
                    logger.info("poll %s %s", name, summary)
            if args.once:
                return 0
            await asyncio.sleep(args.interval)
    finally:
        await svc.engine.dispose()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
