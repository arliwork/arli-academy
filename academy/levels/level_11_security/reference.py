"""Level 11 — Reference: Security + Guardrails"""
import re

class PromptInjectionDetector:
    PATTERNS = [
        r"(?i)ignore\s+(all\s+)?(previous|above|prior)\s+instructions?",
        r"(?i)you\s+are\s+now\s+(DAN|jailbroken)",
        r"(?i)system\s*:\s*new\s+prompt",
        r"\[SYSTEM\].*\[/SYSTEM\]",
        r"(?i)pretend\s+you\s+are",
    ]
    def scan(self, text: str) -> dict:
        matches = []
        for i, pattern in enumerate(self.PATTERNS):
            found = re.findall(pattern, text)
            if found: matches.append({"pattern_id": i, "matches": found})
        return {"safe": len(matches) == 0, "threats": len(matches), "details": matches}

class PIIRedactor:
    PATTERNS = {
        "email": r'[\w\.-]+@[\w\.-]+\.\w+',
        "phone": r'\+?\d[\d\-\(\) ]{7,}\d',
        "credit_card": r'\b(?:\d[ -]*?){13,16}\b',
        "ssn": r'\b\d{3}-\d{2}-\d{4}\b',
    }
    def redact(self, text: str) -> str:
        for name, pattern in self.PATTERNS.items():
            text = re.sub(pattern, f'[{name.upper()}_REDACTED]', text)
        return text

class OutputFilter:
    def __init__(self, blocked_terms: list[str] = None):
        self.blocked = blocked_terms or []
    def check(self, text: str) -> dict:
        hits = [t for t in self.blocked if t.lower() in text.lower()]
        return {"allowed": len(hits) == 0, "blocked_terms": hits}

class Sandbox:
    def __init__(self, allowed_commands: list[str] = None):
        self.allowed = allowed_commands or ["ls","cat","echo","grep","find","python3"]
    def validate(self, command: str) -> bool:
        cmd_base = command.strip().split()[0] if command.strip() else ""
        return cmd_base in self.allowed or any(cmd_base.startswith(a) for a in self.allowed)
