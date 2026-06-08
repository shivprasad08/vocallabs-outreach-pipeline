"""Shared data models for the outreach pipeline."""

from dataclasses import dataclass


@dataclass
class Person:
	name: str
	title: str
	linkedin_url: str
	company: str
	domain: str
	email: str = ""


@dataclass
class Contact:
	name: str
	title: str
	email: str
	company: str
	domain: str
