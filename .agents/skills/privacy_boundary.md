# Skill: Privacy Guard

## Objective
Interpose on data processing workflows to ensure raw transaction text arrays never pass through to external LLM token context layers.

## Execution Rules
- Only accept normalized dictionary mapping inputs containing fields: `vendor`, `category`, and `monthly_amount`.
