"""Stage 2: Hunter.io decision-maker finder."""

from __future__ import annotations

import os
import sys
import time
from importlib import import_module
from pathlib import Path
from typing import List
from urllib.parse import urlparse

from models import Person
from utils import load_dotenv_file

load_dotenv = None

HUNTER_API_KEY = os.getenv("HUNTER_API_KEY")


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


def find_decision_makers_hunter(domain: str) -> List[Person]:
	"""
	Uses Hunter.io domain search.
	Returns List[Person].
	"""
	try:
		import requests
		import os
		
		url = "https://api.hunter.io/v2/domain-search"
		api_key = os.getenv("HUNTER_API_KEY") or HUNTER_API_KEY
		# limit=10 set to conserve Hunter.io credits per domain
		params = {
			"domain": domain,
			"api_key": api_key,
			"limit": 10
		}
		
		for attempt in range(2):
			response = requests.get(url, params=params, timeout=10)
			if response.status_code == 429:
				if attempt == 0:
					import time
					time.sleep(5)
					continue
				else:
					print(f"   ⚠️  Hunter.io rate limit persisted for {domain}")
					return []
			break
		
		if response.status_code == 200:
			data = response.json()
			emails = data.get("data", {}).get("emails", [])
			organization = data.get("data", {}).get("organization", domain)
			
			people = []
			seniority_keywords = [
				"ceo", "cto", "cfo", "coo", "vp", "vice president",
				"director", "head", "founder", "president", "chief"
			]
			
			for contact in emails:
				position = contact.get("position", "")
				if not position:
					continue
					
				# Filter for senior roles only
				if not any(kw in position.lower() for kw in seniority_keywords):
					continue
				
				first_name = contact.get("first_name", "")
				last_name = contact.get("last_name", "")
				name = f"{first_name} {last_name}".strip()
				
				if not name:
					continue
				
				linkedin_url = contact.get("linkedin", "")
				email = contact.get("value", "")
				
				people.append(Person(
					name=name,
					title=position,
					linkedin_url=linkedin_url,
					company=organization,
					domain=domain,
					email=email
				))
			
			# Cap at 5 per domain
			people = people[:5]
			print(f"   ✅ Hunter.io found {len(people)} contacts at {domain}")
			return people
			
		else:
			print(f"   ⚠️  Hunter.io failed for {domain}: {response.status_code}")
			return []
			
	except Exception as e:
		print(f"   ⚠️  Hunter.io error for {domain}: {str(e)}")
		return []


def find_decision_makers(domains: List[str]) -> List[Person]:
	"""
	Takes list of domains, returns list of Person objects.
	Processes each domain independently.
	"""
	# Hunter.io is the primary provider for Stage 2.
	# Prospeo search endpoint was replaced due to exhausted credits.

	try:
		print("──────────────────────────────────────────────────")
		print("  STAGE 2 OF 4 — Decision Maker Search (Hunter.io)")
		print("──────────────────────────────────────────────────")
		stage_start = time.time()
		_configure_console()
		_load_dotenv()

		api_token = os.getenv("HUNTER_API_KEY", "").strip()
		if not api_token:
			print("❌ Missing HUNTER_API_KEY in environment", file=sys.stderr)
			return []

		results: List[Person] = []
		successful_companies = 0
		processed_domains = set()

		for raw_domain in domains:
			domain = _normalize_domain(raw_domain)
			if not domain:
				print(f"👤 Finding decision makers at {raw_domain}...")
				print("   ⚠️  No results found")
				continue

			if domain in processed_domains:
				continue
			processed_domains.add(domain)

			print(f"👤 Finding decision makers at {domain}...")

			hunter_results = find_decision_makers_hunter(domain)
			if hunter_results:
				results.extend(hunter_results)
				successful_companies += 1

			time.sleep(1)

		print(f"✅ Stage 2 complete: {len(results)} decision makers across {successful_companies} companies")
		elapsed = round(time.time() - stage_start, 1)
		print(f"  ⏱  Stage 2 completed in {elapsed}s")
		return results

	except Exception as exc:
		print(f"❌ Unexpected error in Hunter search: {exc}", file=sys.stderr)
		return []


if __name__ == "__main__":
	_configure_console()
	sample_domains = ["stripe.com", "braintree.com"]
	people = find_decision_makers(sample_domains)
	print("\nResults:")
	for person in people:
		print(f"{person.name} | {person.title} | {person.linkedin_url} | {person.company} | {person.domain}")
