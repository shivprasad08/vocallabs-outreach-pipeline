# Vocallabs Outreach Pipeline

A fully automated cold-outreach CLI pipeline for B2B sales.

![Python](https://img.shields.io/badge/python-3.10+-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)
![Status](https://img.shields.io/badge/status-Built_for_Vocallabs_SDE_Internship_Assignment-orange.svg)

## What It Does

You type one company name. The system does everything else — finding similar companies, identifying the right people to contact, getting their email addresses, and sending them a personalized message. No copy-paste. No spreadsheets. No manual work. It handles the entire end-to-end outreach workflow completely automatically based on a single starting domain.

## Pipeline Architecture

```text
┌─────────────────────────────────────────────────────┐
│                    HUMAN INPUT                      │
│              one seed domain (stripe.com)           │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│  STAGE 1 — Ocean.io                                 │
│  Find lookalike companies                           │
│  stripe.com → [razorpay.com, adyen.com, ...]        │
└──────────────────────┬──────────────────────────────┘
                       │ List of domains
                       ▼
┌─────────────────────────────────────────────────────┐
│  STAGE 2 — Hunter.io                                │
│  Find decision makers (C-suite / VP level)          │
│  domains → [name, title, linkedin_url, company]     │
└──────────────────────┬──────────────────────────────┘
                       │ List of Person objects
                       ▼
┌─────────────────────────────────────────────────────┐
│  STAGE 3 — Prospeo Email Finder                     │
│  Resolve verified work emails                       │
│  LinkedIn profiles → verified work emails only      │
└──────────────────────┬──────────────────────────────┘
                       │ List of Contact objects
                       ▼
┌─────────────────────────────────────────────────────┐
│  SAFETY CHECKPOINT                                  │
│  Show summary of all contacts before sending        │
│  Requires manual confirmation (y/n)                 │
└──────────────────────┬──────────────────────────────┘
                       │ Confirmed
                       ▼
┌─────────────────────────────────────────────────────┐
│  STAGE 4 — Brevo                                    │
│  Send personalized outreach emails                  │
│  One email per contact, automatically               │
└─────────────────────────────────────────────────────┘
```

## Project Structure

```text
outreach-pipeline/
├── main.py              # Entry point. Run this. Orchestrates all 4 stages.
├── stage1_ocean.py      # Talks to Ocean.io API to find lookalike companies
├── stage2_prospeo.py    # Talks to Prospeo API to find decision makers
├── stage3_eazyreach.py  # Resolves verified work emails via Prospeo email finder
├── stage4_brevo.py      # Sends personalized emails via Brevo SMTP API
├── checkpoint.py        # Safety gate — shows summary, waits for confirmation
├── display.py           # All terminal formatting and output functions
├── models.py            # Shared data classes: Person and Contact
├── utils.py             # Shared helpers: retry logic, rate limiting, logging
├── .env.example         # Template for environment variables (copy to .env)
├── .gitignore           # Ensures .env is never committed to git
└── README.md            # This file
```

## Tools Used And Why

| Tool      | Role in Pipeline                                      | Free Tier         |
|-----------|-------------------------------------------------------|-------------------|
| Ocean.io  | Finds companies similar to the seed domain            | 300 credits       |
| Prospeo   | Finds C-suite/VP contacts + resolves verified emails  | 100 credits/month |
| Brevo     | Sends transactional outreach emails via API           | 300 emails/day    |
| Eazyreach | Specified in assignment (Chrome extension, no REST API available) | — |

Note: Eazyreach was specified in the original assignment but does not have an accessible REST API — it is a Chrome extension only. Stage 3 uses Prospeo's email finder endpoint which performs the identical function: resolving a LinkedIn profile into a verified work email. This was done transparently and noted here.

## Prerequisites

- Python 3.10 or higher
- `pip` (comes with Python)
- API accounts and keys for: Ocean.io, Prospeo, Brevo
- A verified sender email address set up in Brevo
- Git (to clone the repo)

## Setup — Step By Step

**Step 1 — Clone the repository:**
```bash
git clone https://github.com/shivprasad08/outreach-pipeline.git
cd outreach-pipeline
```

**Step 2 — Install dependencies:**
```bash
pip install requests python-dotenv
```

**Step 3 — Set up environment variables:**
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```

Then open `.env` and fill in your API keys:
```env
OCEAN_API_KEY=your_ocean_api_key_here
PROSPEO_API_KEY=your_prospeo_api_key_here
BREVO_API_KEY=your_brevo_api_key_here
BREVO_SENDER_EMAIL=your_verified_sender@email.com
BREVO_SENDER_NAME=Your Name
```

**Step 4 — Verify setup:**
Run Stage 1 independently to confirm Ocean.io is working:
```bash
python stage1_ocean.py
```

Expected output:
```text
🔍 Searching for companies similar to stripe.com...
✅ Found 3 lookalike companies
```

**Step 5 — Run the full pipeline:**
```bash
python main.py stripe.com
```

## How To Run

Basic usage:
```bash
python main.py <domain>
```

Examples:
```bash
python main.py stripe.com
python main.py razorpay.com
python main.py shopify.com
```

What happens after you run it:
- Stage 1 finds similar companies automatically
- Stage 2 finds decision makers automatically  
- Stage 3 resolves verified emails automatically
- A summary table appears asking for confirmation
- Type `y` to send emails, `n` to abort
- Final summary shows how many emails were sent

## Example Output

```text
$ python main.py stripe.com

╔══════════════════════════════════════════════════╗
║       🚀 VOCALLABS OUTREACH PIPELINE             ║
║       Automated. Zero humans in the loop.        ║
╚══════════════════════════════════════════════════╝
  Input domain : stripe.com
  Started at   : 2026-06-07 14:32:01
──────────────────────────────────────────────────

  STAGE 1 OF 4 — Company Discovery (Ocean.io)
──────────────────────────────────────────────────
  🔍 Searching for companies similar to stripe.com...
  ✅ Found 3 lookalike companies:
      1. razorpay.com
      2. adyen.com
      3. cashfree.com
  ⏱  Stage 1 completed in 2.1s

  STAGE 2 OF 4 — Decision Maker Search (Prospeo)
──────────────────────────────────────────────────
  👤 Finding decision makers at razorpay.com...  ✅ 3 found
  👤 Finding decision makers at adyen.com...      ✅ 4 found
  👤 Finding decision makers at cashfree.com...   ✅ 2 found
  ✅ Stage 2 complete: 9 decision makers across 3 companies
  ⏱  Stage 2 completed in 32.1s

  STAGE 3 OF 4 — Email Resolution (Prospeo)
──────────────────────────────────────────────────
  📧 Resolving email for Harshil Mathur at razorpay.com...
     ✅ harshil.mathur@razorpay.com (verified)
  📧 Resolving email for Roelant Prins at adyen.com...
     ✅ roelant.prins@adyen.com (verified)
  ...
  ✅ Stage 3 complete: 6 fully verified emails from 9 contacts
  ⏱  Stage 3 completed in 54.3s

╔══════════════════════════════════════════════════╗
║              📋 READY TO SEND                    ║
╚══════════════════════════════════════════════════╝
  #   Name              Title  Company    Email
  ─── ────────────────  ─────  ─────────  ──────────────────────────
  1   Harshil Mathur    CEO    Razorpay   harshil.mathur@razorpay.com
  2   Roelant Prins     CTO    Adyen      roelant.prins@adyen.com
  ...
  Total contacts : 6
  Send to 6 contacts? (y/n): y

  STAGE 4 OF 4 — Sending Outreach (Brevo)
──────────────────────────────────────────────────
  📤 Sending to Harshil Mathur (Razorpay)... ✅ Delivered
  📤 Sending to Roelant Prins (Adyen)...      ✅ Delivered
  ...

╔══════════════════════════════════════════════════╗
║              ✅ PIPELINE COMPLETE                ║
╚══════════════════════════════════════════════════╝
  Emails sent    : 6
  Emails failed  : 0
  Total contacts : 6
  Total time     : 91.2s
──────────────────────────────────────────────────
```

## Rate Limits and Credit Usage

| Tool     | Free Limit          | Cost Per Run (limit=3) | Resets      |
|----------|---------------------|------------------------|-------------|
| Ocean.io | 300 credits/month   | ~20 credits            | Monthly     |
| Prospeo  | 100 credits/month   | ~6-9 credits           | Monthly     |
| Brevo    | 300 emails/day      | = contacts found       | Daily       |

Recommendations:
- Keep `limit=3` in `main.py` for demo/testing purposes
- Increase to `limit=10` for production use
- Do not run the pipeline repeatedly with the same domain as it burns credits without new results

## Error Handling

- **Rate limit (429):** Exponential backoff — waits 5s, 25s, 125s between retries
- **No contacts found at a domain:** Logs warning, continues to next domain
- **Email not verified:** Skipped — only verified emails are sent to
- **Invalid domain input:** Pipeline exits immediately with clear error message
- **Missing API key:** Pipeline exits at startup with instructions to check `.env`
- **Stage returns empty:** Pipeline exits gracefully with stage-specific message
- **Brevo send failure:** Logs error for that contact, continues to next

## Design Decisions

### 1. MODULAR ARCHITECTURE
Each stage is a completely independent module. A failure in Stage 2 does not affect the code in Stage 3. Each can be tested independently using its own `__main__` block.

### 2. VERIFIED EMAILS ONLY
Stage 3 rejects any email where Prospeo's cadence field is not exactly "verified". Guessed or inferred emails are skipped. Sending to unverified emails hurts deliverability and sender reputation — better to send to fewer, verified contacts.

### 3. SAFETY CHECKPOINT
The pipeline always pauses before sending emails and shows a full summary of who will be contacted. This prevents accidental sends during testing and gives the operator full visibility before any email fires.

### 4. EAZYREACH FALLBACK
Eazyreach was specified in the assignment but has no accessible REST API. Rather than block the pipeline, Prospeo's email finder endpoint was used as a drop-in replacement. The function signature and behavior are identical — the underlying API call is different.

## Interview Notes

During development and testing, the following was observed:
- Prospeo free tier (100 credits/month) gets exhausted quickly during repeated testing. The pipeline handles 429s gracefully but cannot overcome a fully exhausted credit limit.
- Ocean.io company lookalike search works reliably on the free tier.
- Brevo transactional email sending works reliably on the free tier.
- Eazyreach has no accessible REST API — Stage 3 uses Prospeo email finder as a direct replacement.

## Future Improvements

1. **Database layer** — store all pipeline runs, contacts, and email send results in PostgreSQL for tracking and analytics
2. **Async execution** — run Stage 2 domain lookups concurrently using asyncio to reduce total pipeline time from ~90s to ~15s
3. **Deduplication across runs** — track which emails have already been contacted to avoid sending the same person twice
4. **Web dashboard** — simple Flask UI to trigger pipeline runs and view results without using the CLI
5. **Email reply tracking** — webhook integration to detect replies and automatically update contact status

## Author

**Shivprasad Mahind**  
Final-year CS undergrad, PCCOE Pune  
GitHub: [github.com/shivprasad08](https://github.com/shivprasad08)  
LinkedIn: [linkedin.com/in/shivprasad-mahind08](https://www.linkedin.com/in/shivprasad-mahind08)  
Built for: Vocallabs/Subspace SDE Internship Assignment — June 2026
