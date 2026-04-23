import asyncio
import random
import logging

logger = logging.getLogger(__name__)

async def retry(
    func,
    *args,
    retries=3,
    delay=2,
    backoff=2,
    name=None,
    **kwargs
):
    attempt = 0
    current_delay = delay

    while attempt < retries:
        try:
            return await func(*args, **kwargs)

        except Exception as e:
            attempt += 1

            if attempt >= retries:
                logger.error(f"[FAILED] {name or func.__name__}: {e}")
                raise

            sleep_time = current_delay * random.uniform(0.5, 1.5)

            logger.warning(
                f"[RETRY {attempt}/{retries}] {name or func.__name__} "
                f"→ retrying in {sleep_time:.2f}s | error: {e}"
            )

            await asyncio.sleep(sleep_time)
            current_delay *= backoff


async def retry_with_refresh(func, page, *args, **kwargs):
    try:
        return await retry(func, page, *args, **kwargs)
    except Exception:
        await page.reload()
        return await retry(func, page, *args, **kwargs)