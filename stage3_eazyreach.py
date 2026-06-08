# Stage 3 — Email Resolution
# Primary: Prospeo email finder API (/email-finder endpoint)
# Note: Eazyreach was specified in the assignment but has no
# accessible REST API (Chrome extension only). Prospeo performs
# the identical function and we already have API access.
# This will be noted transparently in the interview.

from __future__ import annotations

import os
import sys
import time
from importlib import import_module
from pathlib import Path
from typing import Any, Dict, List, Tuple

from models import Contact, Person
from utils import load_dotenv_file, post_json

load_dotenv = None

PROSPEO_BASE_URL = "https://api.prospeo.io"
PROSPEO_EMAIL_FINDER_ENDPOINT = "/email-finder"
ALLOWED_CADENCES = {"verified", "guessed"}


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


def _split_name(name: str) -> Tuple[str, str]:
	value = (name or "").strip()
	if not value:
		return "", ""
	if " " not in value:
		return value, ""
	first_name, last_name = value.split(" ", 1)
	return first_name.strip(), last_name.strip()


def _normalize_domain(domain: str) -> str:
	value = (domain or "").strip().lower()
	if value.startswith("http://") or value.startswith("https://"):
		value = value.split("//", 1)[-1]
	value = value.split("/", 1)[0]
	if value.startswith("www."):
		value = value[4:]
	return value


def _clean_text(value: Any) -> str:
	if value is None:
		return ""
	return str(value).strip()


def _extract_email_and_cadence(payload: Dict[str, Any]) -> Tuple[str, str, bool]:
	if payload.get("error") is True:
		return "", "", True

	response = payload.get("response")
	if not isinstance(response, dict):
		return "", "", False

	email_obj = response.get("email")
	if not isinstance(email_obj, dict):
		return "", "", False

	email = _clean_text(email_obj.get("value")).lower()
	cadence = _clean_text(email_obj.get("cadence")).lower()
	return email, cadence, False


def _post_email_finder(api_key: str, first_name: str, last_name: str, company_domain: str) -> Any:
	header_name = os.getenv("PROSPEO_AUTH_HEADER", "X-KEY").strip() or "X-KEY"
	key_prefix = os.getenv("PROSPEO_KEY_PREFIX", "").strip()
	
	headers = {
		"Content-Type": "application/json",
		header_name: f"{key_prefix}{api_key}".strip(),
	}
	payload = {
		"first_name": first_name,
		"last_name": last_name,
		"company": company_domain,
	}
	url = f"{PROSPEO_BASE_URL}{PROSPEO_EMAIL_FINDER_ENDPOINT}"
	return post_json(url, headers=headers, payload=payload, timeout=30)


def _resolve_with_prospeo(person: Person, api_key: str) -> Tuple[str, str]:
	first_name, last_name = _split_name(person.name)
	if not first_name:
		print("   ⚠️ Empty name — skipping")
		return "", ""

	company_domain = _normalize_domain(person.domain)
	if not company_domain:
		print(f"   ⚠️ Missing domain for {person.name} — skipping")
		return "", ""

	max_retries = 3

	for attempt in range(max_retries + 1):
		response = _post_email_finder(api_key, first_name, last_name, company_domain)

		try:
			if response.status_code == 401:
				raise RuntimeError("Invalid Prospeo API key")

			if response.status_code == 429:
				if attempt >= max_retries:
					return "", ""
				time.sleep(2 ** attempt)
				continue

			if not response.ok:
				raise RuntimeError(f"Prospeo request failed with HTTP {response.status_code}: {response.text}")

			payload_json = response.json()
			if not isinstance(payload_json, dict):
				return "", ""

			email, cadence, response_error = _extract_email_and_cadence(payload_json)
			if response_error:
				print(f"⚠️ No email found for {person.name}")
				return "", "no_email_logged"

			if not email:
				return "", ""

			return email, cadence
		finally:
			time.sleep(0.5)

	return "", ""


def resolve_emails(people: List[Person]) -> List[Contact]:
	"""
	Takes List[Person], returns List[Contact] with verified emails.
	Person has: name, title, linkedin_url, company, domain
	Contact has: name, title, email, company, domain
	"""

	_configure_console()
	_load_dotenv()

	api_key = os.getenv("PROSPEO_API_KEY", "").strip()
	if not api_key:
		raise RuntimeError("Missing PROSPEO_API_KEY in environment")

	stage_start = time.monotonic()
	contacts: List[Contact] = []
	seen_emails = set()

	print("──────────────────────────────────────────────────")
	print("  STAGE 3 OF 4 — Email Resolution (Prospeo)")
	print("──────────────────────────────────────────────────")

	for person in people:
		try:
			if person.email:
				print(f"     ✅ {person.email} (from Hunter.io — pre-verified)")
				contacts.append(
					Contact(
						name=person.name,
						title=person.title,
						email=person.email,
						company=person.company,
						domain=person.domain,
					)
				)
				continue

			person_name = (person.name or "").strip()
			if not person_name:
				print("  ⚠️ Empty name — skipping")
				continue

			domain = _normalize_domain(person.domain)
			print(f"  📧 Resolving email for {person_name} at {domain or person.company}...")

			email, cadence = _resolve_with_prospeo(person, api_key)
			if not email:
				if cadence != "no_email_logged":
					print("     ⚠️  No email found — skipping")
				continue

			if cadence == "verified":
				pass
			else:
				print(f"     ⚠️  Email not verified (cadence: {cadence}) — skipping")
				continue

			if email in seen_emails:
				continue

			seen_emails.add(email)
			contacts.append(
				Contact(
					name=person.name,
					title=person.title,
					email=email,
					company=person.company,
					domain=person.domain,
				)
			)
			print(f"     ✅ {email} ({cadence})")

		except RuntimeError as exc:
			if str(exc) == "Invalid Prospeo API key":
				raise
			print(f"     ⚠️  {person.name}: {exc}")
		except Exception as exc:
			print(f"     ⚠️  {person.name}: {exc}")

	elapsed = time.monotonic() - stage_start
	print(f"  ✅ Stage 3 complete: {len(contacts)} fully verified emails from {len(people)} contacts")
	print(f"  ⏱  Stage 3 completed in {elapsed:.1f}s")
	return contacts


if __name__ == "__main__":
	from models import Person

	test_people = [
		Person(
			name="Patrick Collison",
			title="CEO",
			linkedin_url="https://linkedin.com/in/patrickcollison",
			company="Stripe",
			domain="stripe.com"
		),
		Person(
			name="John Collison",
			title="President",
			linkedin_url="https://linkedin.com/in/johncollison",
			company="Stripe",
			domain="stripe.com"
		)
	]
	contacts = resolve_emails(test_people)
	for c in contacts:
		print(f"{c.name} → {c.email}")
