"""Console display helpers for pipeline header/footer."""

from __future__ import annotations

import time
from typing import Any, Dict


def _safe_int(value: Any) -> int:
	try:
		return int(value or 0)
	except Exception:
		return 0


def print_pipeline_header(seed_domain: str) -> None:
	started_at = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
	print("╔══════════════════════════════════════════════════╗")
	print("║       🚀 VOCALLABS OUTREACH PIPELINE             ║")
	print("║       Automated. Zero humans in the loop.        ║")
	print("╚══════════════════════════════════════════════════╝")
	print(f"  Input domain : {seed_domain}")
	print(f"  Started at   : {started_at}")
	print("  ⚠️  Running in DEMO MODE — limit set to 3 domains")
	print("      to conserve Prospeo API credits.")
	print("──────────────────────────────────────────────────")


def print_pipeline_footer(result: Dict[str, Any], total_time: float) -> None:
	sent = _safe_int(result.get("sent") if isinstance(result, dict) else 0)
	failed = _safe_int(result.get("failed") if isinstance(result, dict) else 0)
	total_contacts = sent + failed

	print()
	print("╔══════════════════════════════════════════════════╗")
	print("║              ✅ PIPELINE COMPLETE                ║")
	print("╚══════════════════════════════════════════════════╝")
	print(f"  Emails sent    : {sent}")
	print(f"  Emails failed  : {failed}")
	print(f"  Total contacts : {total_contacts}")
	print(f"  Total time     : {total_time:.1f}s")
	print("──────────────────────────────────────────────────")
