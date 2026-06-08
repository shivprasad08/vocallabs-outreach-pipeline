"""Stage 1: Ocean.io lookalike company search."""

from __future__ import annotations

import os
import sys
import time
from importlib import import_module
from pathlib import Path
from typing import Any
from typing import List, Optional
from urllib.parse import urlparse

from utils import load_dotenv_file, post_json

load_dotenv = None


OCEAN_API_URL = "https://api.ocean.io/v3/search/companies"
MAX_PAGE_SIZE = 10_000


def _configure_console() -> None:
	for stream in (sys.stdout, sys.stderr):
		try:
			stream.reconfigure(encoding="utf-8")
		except Exception:
			pass


def _load_dotenv() -> None:
	global load_dotenv

	if load_dotenv is not None:
		load_dotenv(dotenv_path=Path(__file__).with_name(".env"))
		return

	try:
		dotenv_module = import_module("dotenv")
	except ImportError:
		load_dotenv_file(Path(__file__).with_name(".env"))
		return

	load_dotenv = getattr(dotenv_module, "load_dotenv", None)
	if load_dotenv is not None:
		load_dotenv(dotenv_path=Path(__file__).with_name(".env"))
	else:
		load_dotenv_file(Path(__file__).with_name(".env"))


def _normalize_domain(value: str) -> str:
	"""Return a clean bare domain, if possible."""

	if not value:
		return ""

	candidate = value.strip().lower()
	if not candidate:
		return ""

	if not candidate.startswith(("http://", "https://")):
		candidate = f"https://{candidate}"

	parsed = urlparse(candidate)
	host = parsed.netloc or parsed.path
	if "@" in host:
		host = host.rsplit("@", 1)[-1]
	host = host.split(":", 1)[0]

	if host.startswith("www."):
		host = host[4:]

	return host.strip("/")


def _extract_domains(response_json: dict) -> List[str]:
	domains: List[str] = []
	seen = set()

	for company_entry in response_json.get("companies", []):
		company = company_entry.get("company", company_entry)
		raw_domain = company.get("domain", "") if isinstance(company, dict) else ""
		domain = _normalize_domain(raw_domain)
		if domain and domain not in seen:
			seen.add(domain)
			domains.append(domain)

	return domains


def _request_page(api_token: str, seed_domain: str, limit: int, search_after: Optional[str]) -> Any:
	headers = {
		"X-Api-Token": api_token,
		"Content-Type": "application/json",
		"Accept": "application/json",
		"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
	}
	payload = {
		"size": min(limit, MAX_PAGE_SIZE),
		"companiesFilters": {
			"lookalikeDomains": [seed_domain],
		},
	}
	if search_after:
		payload["searchAfter"] = search_after

	return post_json(OCEAN_API_URL, headers=headers, payload=payload, timeout=30)


# limit=3 set deliberately to conserve Prospeo credits
# increase to 10 for production use
def find_lookalike_domains(seed_domain: str, limit: int = 10) -> List[str]:
	"""
	Takes a seed domain, returns list of similar company domains.
	Returns empty list (not exception) on failure.
	"""

	try:
		print("──────────────────────────────────────────────────")
		print("  STAGE 1 OF 4 — Company Discovery (Ocean.io)")
		print("──────────────────────────────────────────────────")
		stage_start = time.time()
		_configure_console()
		_load_dotenv()

		cleaned_seed = _normalize_domain(seed_domain)
		if not cleaned_seed:
			print(f"❌ Invalid seed domain: {seed_domain}", file=sys.stderr)
			return []

		api_token = os.getenv("OCEAN_API_KEY", "").strip()
		if not api_token:
			print("❌ Missing OCEAN_API_KEY in environment", file=sys.stderr)
			return []

		print(f"🔍 Searching for companies similar to {cleaned_seed}...")

		results: List[str] = []
		seen = {cleaned_seed}
		search_after: Optional[str] = None

		while len(results) < max(limit, 0):
			attempts = 0
			response = None

			while True:
				response = _request_page(api_token, cleaned_seed, limit - len(results), search_after)

				if response.status_code == 429:
					if attempts >= 3:
						print(f"❌ Ocean.io rate limit persisted for {cleaned_seed}", file=sys.stderr)
						return []
					sleep_seconds = 2 ** (attempts + 1)
					attempts += 1
					time.sleep(sleep_seconds)
					continue

				break

			if response is None:
				print(f"❌ Ocean.io request failed for {cleaned_seed}", file=sys.stderr)
				return []

			if response.status_code in (401, 403):
				print("❌ Ocean.io authorization failed. Check OCEAN_API_KEY.", file=sys.stderr)
				return []

			if response.status_code == 500:
				print(f"❌ Ocean.io server error while searching for {cleaned_seed}", file=sys.stderr)
				return []

			if not response.ok:
				print(
					f"❌ Ocean.io request failed with HTTP {response.status_code}: {response.text}",
					file=sys.stderr,
				)
				return []

			payload = response.json()
			page_domains = _extract_domains(payload)

			for domain in page_domains:
				if domain == cleaned_seed or domain in seen:
					continue
				seen.add(domain)
				results.append(domain)
				if len(results) >= limit:
					break

			search_after = payload.get("searchAfter")
			if not search_after or len(results) >= limit:
				break

		print(f"✅ Found {len(results)} lookalike companies:")
		for index, domain in enumerate(results, start=1):
			print(f"   {index}. {domain}")

		elapsed = round(time.time() - stage_start, 1)
		print(f"  ⏱  Stage 1 completed in {elapsed}s")
		return results

	except Exception as exc:
		print(f"❌ Unexpected error in Ocean.io search: {exc}", file=sys.stderr)
		return []


if __name__ == "__main__":
	_configure_console()
	domains = find_lookalike_domains("stripe.com")
	if domains:
		print("\nResults:")
		for domain in domains:
			print(domain)
	else:
		print("\nNo lookalike domains found.")
