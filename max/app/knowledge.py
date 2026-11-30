"""Loads the regulatory knowledge base and renders it as the reference text Max reviews against."""
import json
from functools import lru_cache

from . import config


@lru_cache(maxsize=1)
def load() -> dict:
    kb = {}
    for name in ("jurisdictions", "model_provisions", "codes_of_practice", "standards", "document_types"):
        kb[name] = json.loads((config.KNOWLEDGE_DIR / f"{name}.json").read_text())
    return kb


def jurisdiction_codes() -> list[str]:
    return [j["code"] for j in load()["jurisdictions"]["jurisdictions"]]


def doc_type_codes() -> list[str]:
    return [d["code"] for d in load()["document_types"]["document_types"]]


def options() -> dict:
    """Choices shown in the upload form."""
    kb = load()
    return {
        "jurisdictions": [{"code": j["code"], "name": j["name"]} for j in kb["jurisdictions"]["jurisdictions"]],
        "doc_types": [{"code": d["code"], "name": d["name"]} for d in kb["document_types"]["document_types"]],
        "last_reviewed": kb["jurisdictions"]["_meta"]["last_reviewed"],
        "recent_updates": kb["codes_of_practice"]["_meta"]["recent_updates"],
    }


@lru_cache(maxsize=1)
def reference_text() -> str:
    """The full knowledge base as plain text. Identical for every request so it can be prompt-cached."""
    kb = load()
    out = [f"REGULATORY PARAMETERS (knowledge base last reviewed {kb['jurisdictions']['_meta']['last_reviewed']})", ""]
    out.append("## Jurisdictions and primary legislation")
    out.append(kb["jurisdictions"]["_meta"]["numbering_note"])
    for j in kb["jurisdictions"]["jurisdictions"]:
        out.append(f"\n### {j['code']} - {j['name']} (regulator: {j['regulator']}; harmonised: {'yes' if j['harmonised'] else 'NO'})")
        out.append(f"- Act: {j['act']['title']} <{j['act']['url']}>")
        for r in j["regulations"]:
            out.append(f"- Regulation: {r['title']} <{r['url']}>")
        for o in j.get("other_instruments", []):
            out.append(f"- {o}")
        for n in j.get("notes", []):
            out.append(f"- Note: {n}")

    mp = kb["model_provisions"]
    out.append("\n## Core model WHS Act provisions")
    out += [f"- {p['ref']}: {p['topic']}" for p in mp["act"]]
    out.append("\n## Core model WHS Regulations provisions")
    for p in mp["regulations"]:
        line = f"- {p['ref']}: {p['topic']}"
        if p.get("detail"):
            line += f". {p['detail']}"
        out.append(line)
    out.append("\n## Victorian equivalents (not harmonised)")
    out += [f"- {p['ref']}: {p['topic']}" for p in mp["victoria_equivalents"]]

    cop = kb["codes_of_practice"]
    out.append(f"\n## Codes of practice\n{cop['_meta']['purpose']}")
    out.append("Recent updates:")
    out += [f"- {u}" for u in cop["_meta"]["recent_updates"]]
    out.append("Model Codes (Safe Work Australia):")
    for c in cop["model_codes"]:
        line = f"- {c['title']} [regs: {c['regs']}; topics: {', '.join(c['topics'])}]"
        if c.get("note"):
            line += f" Note: {c['note']}"
        out.append(line)
    out.append("Jurisdiction-specific codes:")
    out += [f"- {c['jurisdiction']}: {c['title']}" for c in cop["jurisdiction_specific_codes"]]
    vic = cop["compliance_codes_vic"]
    out.append(f"Victorian Compliance Codes ({vic['note']}):")
    out += [f"- {c}" for c in vic["codes"]]

    st = kb["standards"]
    out.append(f"\n## Standards\n{st['_meta']['purpose']}")
    out.append("Called up or referenced by regulations:")
    out += [f"- {s['id']} {s['title']} - {s['basis']}" for s in st["called_up_or_referenced_by_regulations"]]
    out.append("Referenced in codes of practice (guidance, not mandatory unless a regulation calls them up):")
    out += [f"- {s['id']} {s['title']} (Code: {s['code']})" for s in st["referenced_in_codes_of_practice"]]
    out.append("Management system and good-practice references (voluntary, never a legal requirement):")
    out += [f"- {s['id']} {s['title']} - {s['basis']}" for s in st["management_system_and_good_practice"]]

    dt = kb["document_types"]
    out.append("\n## Document types in scope and what a complete document contains")
    for d in dt["document_types"]:
        out.append(f"\n### {d['code']}: {d['name']} (anchor: {d['legal_anchor']})")
        out += [f"- {m}" for m in d["must_contain"]]
    out.append("\nOut of scope examples:")
    out += [f"- {x}" for x in dt["out_of_scope_examples"]]
    return "\n".join(out)
