"""Load questionnaire definitions and overlays into a normalized structure."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

import yaml

from app.core.config import get_settings


@dataclass
class EvidenceRequirement:
    type_key: str
    requirement: str  # "required" | "optional"
    accepted_formats: List[str]
    notes: Optional[str] = None


@dataclass
class Question:
    id: str
    group: str
    title: str
    text: str
    answers: List[str]
    routing: Dict[str, str]
    evidence: List[EvidenceRequirement]
    help_summary: Optional[str]
    help_expandable: Optional[str]
    ai_act_references: List[str]
    ui_question: str
    order: int


class QuestionnaireLoader:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.repo_root = self._find_repo_root()
        self.q_root = self.repo_root / "questionnaires"
        self.simple_overrides = self._load_overrides(self.q_root / "_shared" / "simple_text_overrides.yaml")
        self.help_overrides = self._load_overrides(self.q_root / "_shared" / "help_overrides.yaml")
        self.evidence_catalog = self._load_evidence_catalog(self.q_root / "_shared" / "evidence_catalog.yaml")

    def list_questionnaires(self) -> List[dict]:
        """Return summary of available questionnaires."""
        questionnaire_dirs = [d for d in self.q_root.iterdir() if d.is_dir() and not d.name.startswith("_")]
        summaries = []
        for d in questionnaire_dirs:
            questions = self.load_questionnaire(d.name)
            summaries.append(
                {
                    "id": d.name,
                    "title": d.name.replace("_", " ").title(),
                    "question_count": len(questions),
                }
            )
        return summaries

    def load_questionnaire(self, questionnaire_type: str) -> List[Question]:
        """Load a questionnaire into a flat ordered list of Question objects."""
        path = self.q_root / questionnaire_type
        if not path.exists():
            raise FileNotFoundError(f"Unknown questionnaire type: {questionnaire_type}")

        questions: List[Question] = []
        order_counter = 0

        # YAML groups
        group_files = sorted(path.glob("group_*.yaml"))
        for group_file in group_files:
            blocks = self._load_yaml_blocks(group_file)
            group_name = group_file.stem
            for block in blocks:
                q = self._normalize_question(block, group_name, order_counter)
                order_counter += 1
                questions.append(q)

        # JSON graph style (fallback)
        for json_file in path.glob("*.json"):
            try:
                nodes = json.loads(json_file.read_text()).get("nodes", [])
            except json.JSONDecodeError:
                continue
            for node in nodes:
                group_name = json_file.stem
                q = self._normalize_question(node, group_name, order_counter)
                order_counter += 1
                questions.append(q)

        return questions

    def _find_repo_root(self) -> Path:
        current = Path(__file__).resolve()
        for parent in current.parents:
            if (parent / "questionnaires").exists():
                return parent
        return Path.cwd()

    def _load_yaml_blocks(self, path: Path) -> List[dict]:
        """Some source YAML files concatenate multiple items; split by id markers."""
        content = path.read_text()
        blocks: List[str] = []
        buffer: List[str] = []
        for line in content.splitlines():
            if line.startswith("id:") and buffer:
                blocks.append("\n".join(buffer))
                buffer = [line]
            else:
                buffer.append(line)
        if buffer:
            blocks.append("\n".join(buffer))
        parsed: List[dict] = []
        for raw in blocks:
            raw = raw.strip()
            if not raw:
                continue
            try:
                parsed_block = yaml.safe_load(raw)
                if parsed_block:
                    parsed.append(parsed_block)
            except yaml.YAMLError:
                continue
        return parsed

    def _normalize_question(self, raw: dict, group: str, order: int) -> Question:
        qid = raw.get("id") or raw.get("question_id") or f"{group}_{order}"
        title = raw.get("title") or qid
        question_text = raw.get("question") or raw.get("text") or title
        answers_raw = raw.get("answers") or ["YES", "NO", "UNKNOWN"]
        answers = []
        for a in answers_raw:
            if isinstance(a, bool):
                answers.append("YES" if a else "NO")
            elif isinstance(a, str):
                answers.append(a.upper())
            else:
                answers.append(str(a))
        routing = {}
        for k, v in (raw.get("routing") or {}).items():
            if isinstance(k, bool):
                key = "yes" if k else "no"
            else:
                key = str(k).lower()
            routing[key] = v
        evidence = self._normalize_evidence(raw.get("evidence"))
        help_summary = raw.get("help") if isinstance(raw.get("help"), str) else (raw.get("help") or {}).get("summary")
        help_expandable = None
        if isinstance(raw.get("help"), dict):
            help_expandable = raw.get("help", {}).get("details_markdown") or raw.get("help", {}).get("details")
        elif isinstance(raw.get("help"), str):
            help_expandable = raw.get("help")
        ai_act_refs = []
        for ref in raw.get("legal_refs", []) or raw.get("ai_act_refs", []):
            if isinstance(ref, dict):
                ai_act_refs.append(ref.get("ref") or ref.get("article") or "")
            elif isinstance(ref, str):
                ai_act_refs.append(ref)

        ui_question = self._simple_question_text(qid, question_text)
        help_expandable_override = self.help_overrides.get(qid, {}).get("help_expandable")
        if help_expandable_override:
            help_expandable = help_expandable_override

        group_label = raw.get("no") or group

        return Question(
            id=qid,
            group=group_label,
            title=title,
            text=question_text,
            answers=answers,
            routing=routing,
            evidence=evidence,
            help_summary=help_summary,
            help_expandable=help_expandable or question_text,
            ai_act_references=[r for r in ai_act_refs if r],
            ui_question=ui_question,
            order=order,
        )

    def _normalize_evidence(self, evidence_raw) -> List[EvidenceRequirement]:
        if not evidence_raw:
            return []
        requirements: List[EvidenceRequirement] = []
        if isinstance(evidence_raw, list):
            for item in evidence_raw:
                if not isinstance(item, dict):
                    continue
                requirement = item.get("requirement") or ("required" if item.get("required") else "optional")
                type_key = item.get("id") or item.get("type") or "unspecified"
                catalog_entry = self.evidence_catalog.get(type_key, {})
                accepted = item.get("accepted_types") or item.get("types") or catalog_entry.get("allowed_formats", [])
                notes = item.get("notes") or catalog_entry.get("description")
                requirements.append(
                    EvidenceRequirement(
                        type_key=type_key,
                        requirement=str(requirement).lower(),
                        accepted_formats=accepted,
                        notes=notes,
                    )
                )
        elif isinstance(evidence_raw, dict):
            requirement = "required" if evidence_raw.get("required") else "optional"
            for type_key in evidence_raw.get("types", []) or ["unspecified"]:
                catalog_entry = self.evidence_catalog.get(type_key, {})
                requirements.append(
                    EvidenceRequirement(
                        type_key=type_key,
                        requirement=requirement,
                        accepted_formats=catalog_entry.get("allowed_formats", []),
                        notes=catalog_entry.get("description"),
                    )
                )
        return requirements

    def _simple_question_text(self, qid: str, question_text: str) -> str:
        override = self.simple_overrides.get(qid, {}).get("question_simple")
        if override:
            return override
        text = question_text.strip().replace("\n", " ")
        # Heuristic: use first sentence or truncate
        if "." in text and len(text.split(".")[0]) > 12:
            candidate = text.split(".")[0].strip()
        else:
            candidate = text[:160]
        return candidate

    def _load_overrides(self, path: Path) -> Dict[str, dict]:
        if not path.exists():
            return {}
        data = yaml.safe_load(path.read_text()) or {}
        if isinstance(data, dict) and "overrides" in data:
            return data.get("overrides", {})
        if isinstance(data, dict):
            return data
        return {}

    def _load_evidence_catalog(self, path: Path) -> Dict[str, dict]:
        if not path.exists():
            return {}
        data = yaml.safe_load(path.read_text()) or {}
        catalog_entries = {}
        for item in data.get("evidence_types", []):
            if "type" in item:
                catalog_entries[item["type"]] = item
        return catalog_entries
