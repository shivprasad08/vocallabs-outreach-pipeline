"""Shared helpers for logging, rate limiting, retry logic, and HTTP calls."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional
from urllib import error as urllib_error
from urllib import request as urllib_request


@dataclass
class SimpleResponse:
	status_code: int
	body: str
	_url: str = ""

	@property
	def ok(self) -> bool:
		return 200 <= self.status_code < 400

	@property
	def text(self) -> str:
		return self.body

	def json(self) -> Any:
		return json.loads(self.body or "null")


def post_json(url: str, headers: Dict[str, str], payload: Dict[str, Any], timeout: int = 30) -> Any:
	"""POST JSON using requests when available, otherwise urllib."""

	try:
		import requests as requests_module  # type: ignore

		return requests_module.post(url, headers=headers, json=payload, timeout=timeout)
	except Exception:
		body = json.dumps(payload).encode("utf-8")
		req = urllib_request.Request(url, data=body, headers=headers, method="POST")
		try:
			with urllib_request.urlopen(req, timeout=timeout) as response:
				text = response.read().decode("utf-8", errors="replace")
				return SimpleResponse(status_code=getattr(response, "status", 200), body=text, _url=url)
		except urllib_error.HTTPError as exc:
			text = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
			return SimpleResponse(status_code=getattr(exc, "code", 500), body=text, _url=url)


def load_dotenv_file(path: str | Path) -> bool:
	"""Load KEY=VALUE pairs from a .env file without external dependencies."""

	file_path = Path(path)
	if not file_path.exists():
		return False

	loaded = False
	for raw_line in file_path.read_text(encoding="utf-8").splitlines():
		line = raw_line.strip()
		if not line or line.startswith("#"):
			continue
		if line.startswith("export "):
			line = line[len("export "):].strip()
		if "=" not in line:
			continue
		key, value = line.split("=", 1)
		key = key.strip()
		value = value.strip().strip('"').strip("'")
		if key:
			os.environ[key] = value
			loaded = True

	return loaded
