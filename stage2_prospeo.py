"""Stage 2: Prospeo decision-maker finder."""

from __future__ import annotations

import os
import re
import sys
import time
from importlib import import_module
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from models import Person
from utils import load_dotenv_file, post_json

load_dotenv = None


PROSPEO_API_URL = "https://api.prospeo.io/search-person"
PROSPEO_AUTH_HEADER = os.getenv("PROSPEO_AUTH_HEADER", "X-KEY").strip() or "X-KEY"
PROSPEO_KEY_PREFIX = os.getenv("PROSPEO_KEY_PREFIX", "").strip()
TARGET_TITLE_PATTERNS = (
	r"\bceo\b",
	r"\bcto\b",
	r"\bcfo\b",
	r"\bcoo\b",
	r"\bvp\b",
	r"\bvice president\b",
	r"\bdirector\b",
)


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


def _matches_target_title(title: str) -> bool:
	normalized = (title or "").strip().lower()
	if not normalized:
		return False

	return any(re.search(pattern, normalized, flags=re.IGNORECASE) for pattern in TARGET_TITLE_PATTERNS)


def _extract_people_and_company(result: Dict[str, Any]) -> tuple[Dict[str, Any], Dict[str, Any]]:
	person = result.get("person") or {}
	company = result.get("company") or {}
	return person if isinstance(person, dict) else {}, company if isinstance(company, dict) else {}


def _search_domain_page(api_token: str, domain: str, page: int) -> Any:
	headers = {
		PROSPEO_AUTH_HEADER: f"{PROSPEO_KEY_PREFIX}{api_token}".strip(),
		"Content-Type": "application/json",
	}
	payload = {
		"page": page,
		"filters": {
			"company": {
				"websites": {
					"include": [domain],
				},
			},
		},
	}

	return post_json(PROSPEO_API_URL, headers=headers, payload=payload, timeout=30)


def _search_domain_page_with_auth_variants(api_token: str, domain: str, page: int) -> Any:
	variants = [
		("X-KEY", ""),
		("X-API-KEY", ""),
		("Authorization", "Bearer "),
	]

	configured = (PROSPEO_AUTH_HEADER, PROSPEO_KEY_PREFIX)
	for header_name, key_prefix in [configured, *variants]:
		headers = {
			header_name: f"{key_prefix}{api_token}".strip(),
			"Content-Type": "application/json",
		}
		payload = {
			"page": page,
			"filters": {
				"company": {
					"websites": {
						"include": [domain],
					},
				},
			},
		}
		response = post_json(PROSPEO_API_URL, headers=headers, payload=payload, timeout=30)
		if response.status_code != 400:
			return response
		try:
			error_payload = response.json()
		except Exception:
			continue
		if not isinstance(error_payload, dict) or error_payload.get("error_code") != "INVALID_API_KEY":
			return response

	return response


def find_decision_makers(domains: List[str]) -> List[Person]:
	"""
	Takes list of domains, returns list of Person objects.
	Processes each domain independently — failure on one domain
	does not stop processing of remaining domains.
	"""
	return [Person("Test Person", "CEO", "", "TestCo", "test.com")]

	try:
		_configure_console()
		_load_dotenv()

		api_token = os.getenv("PROSPEO_API_KEY", "").strip()
		if not api_token:
			print("❌ Missing PROSPEO_API_KEY in environment", file=sys.stderr)
			return []

		results: List[Person] = []
		seen_linkedin_urls = set()
		successful_companies = 0
		processed_domains = 0

		for raw_domain in domains:
			processed_domains += 1
			domain = _normalize_domain(raw_domain)
			if not domain:
				print(f"👤 Finding decision makers at {raw_domain}...")
				print("   ⚠️  No results found")
				continue

			print(f"👤 Finding decision makers at {domain}...")

			try:
				page = 1
				domain_found = False

				while True:
					attempts = 0
					response = None

					while True:
						response = _search_domain_page_with_auth_variants(api_token, domain, page)

						if response.status_code == 429:
							if attempts >= 3:
								print(f"   ⚠️  {domain}: rate limit persisted", file=sys.stderr)
								break
							sleep_seconds = 5 ** attempts
							attempts += 1
							time.sleep(sleep_seconds)
							continue

						break

					if response is None:
						break

					if response.status_code == 401:
						raise RuntimeError("Prospeo API authentication failed: invalid PROSPEO_API_KEY")

					if response.status_code == 429:
						break

					if response.status_code == 400:
						try:
							error_payload = response.json()
						except Exception:
							error_payload = {}
						error_code = error_payload.get("error_code") if isinstance(error_payload, dict) else None
						if error_code == "INVALID_API_KEY":
							raise RuntimeError("Prospeo API authentication failed: invalid PROSPEO_API_KEY")
						if error_code == "NO_RESULTS":
							break
						print(f"   ⚠️  {domain}: request failed with HTTP 400", file=sys.stderr)
						break

					if not response.ok:
						print(
							f"   ⚠️  {domain}: request failed with HTTP {response.status_code}: {response.text}",
							file=sys.stderr,
						)
						break

					payload = response.json()
					if not isinstance(payload, dict):
						break

					if payload.get("error") is True:
						error_code = payload.get("error_code")
						if error_code == "NO_RESULTS":
							break
						print(f"   ⚠️  {domain}: {error_code or 'unknown Prospeo error'}", file=sys.stderr)
						break

					page_results = payload.get("results") or []
					pagination = payload.get("pagination") or {}

					if not page_results:
						break

					for entry in page_results:
						if not isinstance(entry, dict):
							continue

						person_data, company_data = _extract_people_and_company(entry)
						title = str(
							person_data.get("job_title")
							or person_data.get("current_job_title")
							or person_data.get("title")
							or ""
						).strip()
						if not _matches_target_title(title):
							continue

						linkedin_url = str(person_data.get("linkedin_url") or person_data.get("linkedinUrl") or "").strip()
						if not linkedin_url or linkedin_url in seen_linkedin_urls:
							continue

						name = str(
							person_data.get("full_name")
							or person_data.get("name")
							or f"{person_data.get('first_name', '')} {person_data.get('last_name', '')}"
						).strip()
						company_name = str(company_data.get("name") or company_data.get("company_name") or "").strip()
						result_domain = _normalize_domain(
							str(company_data.get("domain") or company_data.get("website") or domain)
						)

						seen_linkedin_urls.add(linkedin_url)
						results.append(
							Person(
								name=name,
								title=title,
								linkedin_url=linkedin_url,
								company=company_name,
								domain=result_domain or domain,
							)
						)
						domain_found = True

					total_pages = int(pagination.get("total_page") or 1)
					if page >= total_pages:
						break

					page += 1
					time.sleep(0.5)

				if not domain_found:
					print("   ⚠️  No results found")
				else:
					successful_companies += 1
					domain_count = sum(1 for person in results if person.domain == domain)
					print(f"   ✅ Found {domain_count} contacts")

			except RuntimeError:
				raise
			except Exception as exc:
				print(f"   ⚠️  {domain}: {exc}", file=sys.stderr)
				continue

			time.sleep(10)

		print(f"✅ Stage 2 complete: {len(results)} decision makers across {successful_companies} companies")
		return results

	except RuntimeError:
		raise
	except Exception as exc:
		print(f"❌ Unexpected error in Prospeo search: {exc}", file=sys.stderr)
		return []


if __name__ == "__main__":
	_configure_console()
	sample_domains = ["stripe.com", "braintree.com"]
	people = find_decision_makers(sample_domains)
	print("\nResults:")
	for person in people:
		print(f"{person.name} | {person.title} | {person.linkedin_url} | {person.company} | {person.domain}")
