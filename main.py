"""Entry point for the outreach pipeline."""

from __future__ import annotations

import os
import sys
import time
from typing import List

from checkpoint import confirm_send
from display import print_pipeline_footer, print_pipeline_header
from models import Contact, Person
from stage1_ocean import find_lookalike_domains
from stage2_prospeo import find_decision_makers
from stage3_eazyreach import resolve_emails
from stage4_brevo import send_outreach
from utils import load_dotenv_file

try:
	from dotenv import load_dotenv
except Exception:
	load_dotenv = None


def _configure_console() -> None:
	for stream in (sys.stdout, sys.stderr):
		try:
			stream.reconfigure(encoding="utf-8")
		except Exception:
			pass


def _load_env() -> None:
	dotenv_path = os.path.join(os.path.dirname(__file__), ".env")
	if load_dotenv is not None:
		load_dotenv(dotenv_path=dotenv_path)
	else:
		load_dotenv_file(dotenv_path)


def _require_env_keys() -> None:
	required_keys = [
		"OCEAN_API_KEY",
		"PROSPEO_API_KEY",
		"BREVO_API_KEY",
		"BREVO_SENDER_EMAIL",
		"BREVO_SENDER_NAME",
	]
	missing = [key for key in required_keys if not os.getenv(key, "").strip()]
	if missing:
		print("❌ Missing required environment variables:")
		for key in missing:
			print(f"   - {key}")
		raise SystemExit(1)


def _validate_seed_domain(seed_domain: str) -> str:
	value = (seed_domain or "").strip().lower()
	if "." not in value or value.startswith("http"):
		print("❌ Invalid domain. Use format: stripe.com")
		raise SystemExit(1)
	return value


def _dedupe_contacts(contacts: List[Contact]) -> List[Contact]:
	seen = set()
	unique_contacts: List[Contact] = []

	for contact in contacts:
		key = contact.email.strip().lower()
		if not key or key in seen:
			continue
		seen.add(key)
		unique_contacts.append(contact)

	return unique_contacts


def run_pipeline(seed_domain: str) -> None:
	_configure_console()
	_load_env()
	_require_env_keys()
	seed_domain = _validate_seed_domain(seed_domain)
	pipeline_start = time.time()

	print_pipeline_header(seed_domain)

	try:
		lookalike_domains: List[str] = find_lookalike_domains(seed_domain, limit=3) or []
	except Exception as exc:
		print(f"❌ Stage 1 failed: {exc}")
		raise SystemExit(1)
	if not lookalike_domains:
		print("❌ Stage 1 returned no domains. Exiting.")
		raise SystemExit(1)

	print()
	try:
		people: List[Person] = find_decision_makers(lookalike_domains) or []
	except Exception as exc:
		print(f"❌ Stage 2 failed: {exc}")
		raise SystemExit(1)
	if not people:
		print("❌ Stage 2 returned no contacts. Exiting.")
		raise SystemExit(1)

	print()
	try:
		contacts: List[Contact] = resolve_emails(people) or []
	except Exception as exc:
		print(f"❌ Stage 3 failed: {exc}")
		raise SystemExit(1)
	if not contacts:
		print("❌ Stage 3 resolved no emails. Exiting.")
		raise SystemExit(1)

	contacts = _dedupe_contacts(contacts)
	print()

	try:
		confirmed = confirm_send(contacts)
	except Exception as exc:
		print(f"❌ Checkpoint failed: {exc}")
		raise SystemExit(1)

	if not confirmed:
		print("❌ Aborted. No emails were sent.")
		raise SystemExit(0)

	print()
	try:
		result = send_outreach(contacts)
	except Exception as exc:
		print(f"❌ Stage 4 failed: {exc}")
		raise SystemExit(1)

	total_time = time.time() - pipeline_start
	print_pipeline_footer(result, total_time)


if __name__ == "__main__":
	if len(sys.argv) != 2:
		print("Usage: python main.py <domain>")
		print("Example: python main.py stripe.com")
		sys.exit(1)
	run_pipeline(sys.argv[1])
