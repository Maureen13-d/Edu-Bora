"""Curriculum knowledge base loader.

Loads the KICD-derived curriculum JSON plus team annotations, validates
integrity, and exposes lookups used by the AI engine and the adaptive engine.

KICD-sourced data (grade-*.json) and team annotations (annotations/*.json)
are kept separate on purpose: annotations are our own judgement and must
never be presented to users as official curriculum.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

KB_ROOT = Path(__file__).resolve().parents[3] / "curriculum" / "kenya-cbc" / "integrated-science"

SUB_STRAND_ID = re.compile(r"^IS-G[789]-\d\.\d$")
OUTCOME_ID = re.compile(r"^IS-G[789]-\d\.\d-[a-z]$")
DOMAINS = {"knowledge", "skill", "attitude"}


class CurriculumError(ValueError):
    """Raised when the knowledge base fails an integrity check."""


@dataclass(frozen=True)
class SubStrand:
    id: str
    grade: int
    strand_id: str
    strand_title: str
    number: str
    title: str
    suggested_lessons: int
    content_scope: tuple[str, ...]
    exclusions: tuple[str, ...]
    learning_outcomes: tuple[dict, ...]
    key_inquiry_questions: tuple[str, ...]
    core_competencies: tuple[str, ...]
    values: tuple[str, ...]
    pcis: tuple[str, ...]
    raw: dict = field(repr=False, compare=False)

    @property
    def outcome_ids(self) -> list[str]:
        return [o["id"] for o in self.learning_outcomes]


@dataclass
class CurriculumKB:
    manifest: dict
    sub_strands: dict[str, SubStrand]
    outcomes: dict[str, dict]
    sdg12: dict[str, dict]
    prerequisites: list[dict]
    policy: dict

    # ---- lookups -------------------------------------------------------
    def get(self, sub_strand_id: str) -> SubStrand:
        try:
            return self.sub_strands[sub_strand_id]
        except KeyError:
            raise KeyError(f"Unknown sub-strand: {sub_strand_id}") from None

    def by_grade(self, grade: int) -> list[SubStrand]:
        return [s for s in self.sub_strands.values() if s.grade == grade]

    def prerequisites_of(self, sub_strand_id: str, hard_only: bool = False) -> list[str]:
        return [
            e["from"] for e in self.prerequisites
            if e["to"] == sub_strand_id and (not hard_only or e["type"] == "hard")
        ]

    def is_restricted(self, sub_strand_id: str) -> bool:
        return any(r["sub_strand"] == sub_strand_id for r in self.policy["restricted_sub_strands"])

    def safety_rules(self, sub_strand_id: str) -> list[str]:
        return [r["rule"] for r in self.policy["practical_safety_sub_strands"] if r["sub_strand"] == sub_strand_id]

    def search(self, query: str, grade: int | None = None) -> list[SubStrand]:
        """Simple keyword search over titles, scope and outcomes (ranked by hits)."""
        terms = [t for t in re.findall(r"\w+", query.lower()) if len(t) > 2]
        scored = []
        for s in self.sub_strands.values():
            if grade is not None and s.grade != grade:
                continue
            hay = " ".join([s.title, *s.content_scope, *(o["text"] for o in s.learning_outcomes)]).lower()
            score = sum(hay.count(t) for t in terms) + 3 * sum(t in s.title.lower() for t in terms)
            if score:
                scored.append((score, s))
        return [s for _, s in sorted(scored, key=lambda x: (-x[0], x[1].id))]

    def grounding_context(self, sub_strand_id: str) -> dict:
        """The exact, minimal payload passed to the LLM for a sub-strand."""
        s = self.get(sub_strand_id)
        return {
            "curriculum": f"Kenya CBC Junior School, Integrated Science, Grade {s.grade}",
            "strand": f"{s.strand_id.split('-')[-1]} {s.strand_title}",
            "sub_strand": f"{s.number} {s.title}",
            "content_scope": list(s.content_scope),
            "out_of_scope": list(s.exclusions),
            "learning_outcomes": [{"id": o["id"], "text": o["text"]} for o in s.learning_outcomes],
            "key_inquiry_questions": list(s.key_inquiry_questions),
            "sdg12_hook": self.sdg12.get(sub_strand_id, {}).get("hook"),
            "safety_rules": self.safety_rules(sub_strand_id),
            "personalisation_allowed": not self.is_restricted(sub_strand_id),
        }


def _read(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def load_kb(root: Path = KB_ROOT) -> CurriculumKB:
    manifest = _read(root / "manifest.json")
    sub_strands: dict[str, SubStrand] = {}
    outcomes: dict[str, dict] = {}
    errors: list[str] = []

    for src in manifest["sources"]:
        doc = _read(root / src["file"])
        grade = doc["grade"]
        if grade != src["grade"]:
            errors.append(f"{src['file']}: grade {grade} does not match manifest {src['grade']}")
        lesson_sum = 0
        for strand in doc["strands"]:
            for ss in strand["sub_strands"]:
                sid = ss["id"]
                if not SUB_STRAND_ID.match(sid) or not sid.startswith(f"IS-G{grade}-"):
                    errors.append(f"bad sub-strand id {sid}")
                if sid in sub_strands:
                    errors.append(f"duplicate sub-strand id {sid}")
                if not ss["learning_outcomes"]:
                    errors.append(f"{sid}: no learning outcomes")
                for o in ss["learning_outcomes"]:
                    if not OUTCOME_ID.match(o["id"]) or not o["id"].startswith(sid + "-"):
                        errors.append(f"{sid}: bad outcome id {o['id']}")
                    if o["domain"] not in DOMAINS:
                        errors.append(f"{o['id']}: bad domain {o['domain']}")
                    if o["id"] in outcomes:
                        errors.append(f"duplicate outcome id {o['id']}")
                    outcomes[o["id"]] = {**o, "sub_strand": sid, "grade": grade}
                unknown = set(ss["core_competencies"]) - set(manifest["core_competencies"])
                if unknown:
                    errors.append(f"{sid}: unknown competencies {sorted(unknown)}")
                lesson_sum += ss["suggested_lessons"]
                sub_strands[sid] = SubStrand(
                    id=sid, grade=grade, strand_id=strand["id"], strand_title=strand["title"],
                    number=ss["number"], title=ss["title"], suggested_lessons=ss["suggested_lessons"],
                    content_scope=tuple(ss["content_scope"]), exclusions=tuple(ss["exclusions"]),
                    learning_outcomes=tuple(ss["learning_outcomes"]),
                    key_inquiry_questions=tuple(ss["key_inquiry_questions"]),
                    core_competencies=tuple(ss["core_competencies"]), values=tuple(ss["values"]),
                    pcis=tuple(ss["pcis"]), raw=ss,
                )
        if lesson_sum != doc["total_suggested_lessons"]:
            errors.append(f"grade {grade}: lessons sum to {lesson_sum}, expected {doc['total_suggested_lessons']}")

    ann = root / "annotations"
    sdg = _read(ann / "sdg12.json")
    prereq = _read(ann / "prerequisites.json")["edges"]
    policy = _read(ann / "content-policy.json")

    sdg_map = {}
    for link in sdg["links"]:
        if link["sub_strand"] not in sub_strands:
            errors.append(f"sdg12: unknown sub-strand {link['sub_strand']}")
        bad_targets = set(link["targets"]) - set(sdg["sdg_targets_used"])
        if bad_targets:
            errors.append(f"sdg12: {link['sub_strand']} uses undefined targets {sorted(bad_targets)}")
        sdg_map[link["sub_strand"]] = link

    for e in prereq:
        for end in (e["from"], e["to"]):
            if end not in sub_strands:
                errors.append(f"prerequisites: unknown sub-strand {end}")
        if e["from"] == e["to"]:
            errors.append(f"prerequisites: self-loop on {e['from']}")
        if e["from"] in sub_strands and e["to"] in sub_strands:
            if sub_strands[e["from"]].grade > sub_strands[e["to"]].grade:
                errors.append(f"prerequisites: {e['from']} is in a later grade than {e['to']}")
    if _has_cycle(prereq):
        errors.append("prerequisites: graph contains a cycle")

    for key in ("restricted_sub_strands", "practical_safety_sub_strands"):
        for r in policy[key]:
            if r["sub_strand"] not in sub_strands:
                errors.append(f"content-policy: unknown sub-strand {r['sub_strand']}")

    if errors:
        raise CurriculumError("Curriculum KB failed validation:\n- " + "\n- ".join(errors))

    return CurriculumKB(manifest, sub_strands, outcomes, sdg_map, prereq, policy)


def _has_cycle(edges: list[dict]) -> bool:
    graph: dict[str, list[str]] = {}
    for e in edges:
        graph.setdefault(e["from"], []).append(e["to"])
    state: dict[str, int] = {}

    def visit(n: str) -> bool:
        if state.get(n) == 1:
            return True
        if state.get(n) == 2:
            return False
        state[n] = 1
        if any(visit(m) for m in graph.get(n, [])):
            return True
        state[n] = 2
        return False

    return any(visit(n) for n in list(graph))


@lru_cache(maxsize=1)
def get_kb() -> CurriculumKB:
    return load_kb()


if __name__ == "__main__":
    kb = load_kb()
    for g in (7, 8, 9):
        subs = kb.by_grade(g)
        print(f"Grade {g}: {len(subs)} sub-strands, "
              f"{sum(len(s.learning_outcomes) for s in subs)} outcomes, "
              f"{sum(s.suggested_lessons for s in subs)} lessons")
    print(f"SDG 12 links: {len(kb.sdg12)}, prerequisite edges: {len(kb.prerequisites)}")
