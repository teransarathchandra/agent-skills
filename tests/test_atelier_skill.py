"""Structure and regression checks for skills/atelier (each found by a review or a validation run)."""
import re
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "skills" / "atelier"
FIELDS = ["Looks like", "Why it reads generic", "Problem when", "Instead", "Justified when"]


def read(rel: str) -> str:
    return (SKILL / rel).read_text(encoding="utf-8")


class AtelierStructure(unittest.TestCase):
    def test_user_invoked_only(self):
        front = read("SKILL.md").split("---")[1]
        self.assertIn("disable-model-invocation: true", front)

    def test_skill_md_stays_short(self):
        self.assertLessEqual(len(read("SKILL.md").splitlines()), 150)

    def test_every_reference_is_named_and_present(self):
        named = set(re.findall(r"references/([\w-]+\.md)", read("SKILL.md")))
        present = {p.name for p in (SKILL / "references").glob("*.md")}
        self.assertEqual(named, present)
        for name in present:
            self.assertLessEqual(len(read(f"references/{name}").splitlines()), 250, name)

    def test_required_phrases(self):
        for rel, phrase in {"references/critique.md": "not captured",
                            "references/design-md.md": "## Atelier direction",
                            "references/product.md": "preserve"}.items():
            self.assertIn(phrase, read(rel), rel)

    def test_patterns_have_all_five_fields(self):
        entries = [e for e in re.split(r"\n## ", read("references/patterns.md"))[1:]
                   if not e.startswith("Contents")]
        self.assertGreaterEqual(len(entries), 16)
        for entry in entries:
            for field in FIELDS:
                self.assertIn(field, entry, entry.splitlines()[0])


class AtelierRegressions(unittest.TestCase):
    def test_review_fixes(self):
        skill, readme = read("SKILL.md"), read("README.md")
        self.assertIn("Refining with a person present", skill)
        self.assertNotIn("Where DESIGN.md conflicts", skill)  # the rule lives in design-md.md only
        self.assertIn("contrast ratios", skill)
        self.assertIn("MSYS_NO_PATHCONV=1", readme)
        self.assertNotIn('reduced_motion="reduce")', read("references/critique.md"))
        refs = (read("references/direction.md") + read("references/color.md")).lower()
        for word in ["harbour", "coastal hotel", "logistics console"]:  # validation scenarios
            self.assertNotIn(word, refs)

    def test_quality_round(self):
        self.assertIn("Photo-led surfaces", read("references/imagery.md"))
        self.assertIn("reference captures", read("references/critique.md"))
        self.assertIn("Reference captures are mandatory", read("references/direction.md"))
        self.assertIn("review/references/", read("SKILL.md"))
        self.assertIn("## One section formula, repeated", read("references/patterns.md"))

    def test_stack_round(self):
        stack = read("references/stack.md")
        for section in ["Install policy", "Platform first", "Headless primitives", "Effect libraries",
                        "Default-theme tells", "Default kit for new apps and dashboards"]:
            self.assertIn(section, stack)

    def test_minor_gaps(self):
        design_md, skill = read("references/design-md.md"), read("SKILL.md")
        self.assertIn("## When DESIGN.md forbids edits", design_md)
        self.assertIn("DESIGN.atelier.md", design_md)
        step3 = design_md.split("\n3. ")[1].split("\n4. ")[0]
        self.assertIn("forbids edits", step3)  # the exception is reached before any edit
        self.assertIn("4.5:1", skill)
        self.assertIn("3:1", skill)
        self.assertIn("atelier-reviewer", read("references/critique.md"))
        agent = (SKILL.parent.parent / "agents" / "atelier-reviewer.md").read_text(encoding="utf-8")
        tools = re.search(r"^tools:\s*(.+)$", agent, re.M).group(1)
        self.assertEqual({t.strip() for t in tools.split(",")}, {"Read", "Glob", "Grep"})

    def test_the_persons_bar_comes_before_the_skills_taste(self):
        # 0.13: a run threw away the person's words as generic, chose its own references, banned the genre the person
        # wanted and called zero findings done. Each rule that closed that gap is pinned here.
        skill, product, direction = read("SKILL.md"), read("references/product.md"), read("references/direction.md")
        critique, interaction = read("references/critique.md"), read("references/interaction.md")
        self.assertNotIn('The goal is not "premium"', skill)
        for phrase in ["the asks", "taste anchors", "Zero measured findings is hygiene, not done", "First-view sketches"]:
            self.assertIn(phrase, skill)
        self.assertIn("## The asks", product)
        self.assertIn("## Taste anchors", product)
        self.assertIn("| Personal brand / portfolio |", product)
        self.assertIn("never recommend dropping an ask", product)
        self.assertIn("**Asked for**", direction)
        self.assertIn("### First-view sketches", direction)
        self.assertIn("The avoid list never contradicts the person", direction)
        self.assertIn("Never recreate a specific site's layout", direction)  # anchors are a bar, not a template
        self.assertIn("**The asks.**", critique)
        self.assertIn('motion: "expressive"', interaction)
        agent = (SKILL.parent.parent / "agents" / "atelier-reviewer.md").read_text(encoding="utf-8")
        self.assertIn("taste anchors", agent)

    def test_every_kind_of_product_gets_the_persons_bar_and_apps_have_a_path(self):
        # The asks and the anchors are not only for portfolios; native apps get their own evidence path, since capture
        # reads web pages only.
        skill, product, mobile = read("SKILL.md"), read("references/product.md"), read("references/mobile.md")
        self.assertIn("For any new surface or redesign with a person present", skill)
        self.assertIn("references/mobile.md", skill)
        self.assertIn("| Mobile app (native or cross-platform) |", product)
        self.assertIn("apps for an app, tools for a tool", product)
        for phrase in ["xcrun simctl io booted screenshot", "adb exec-out screencap -p", "performAccessibilityAudit",
                       "44×44 pt", "48×48 dp", "Not rendered on a device", "atelier.py sheet"]:
            self.assertIn(phrase, mobile)
        self.assertIn("**Platform (mobile apps).**", read("references/critique.md"))
        # An app's anchors are screenshots, not web captures; and it is judged only on the platforms it ships to.
        self.assertIn("a mobile app's anchors may all be screenshots", skill)
        self.assertIn("no web capture is required", read("references/direction.md"))
        self.assertIn("no live web capture is needed for an app's anchors", mobile)
        self.assertIn("On each platform the app actually ships to, and only those", read("references/critique.md"))
        self.assertIn("the person asked for 3D", read("references/stack.md"))

    def test_measured_evidence_round(self):
        skill, critique = read("SKILL.md"), read("references/critique.md")
        for phrase in ["scripts/atelier.py capture", "--pseudo-locale", "--compare", "review/STATE.md",
                       "review/BRIEF.md", "direction board", "ledger", 'version: "0.14.0"', "compatibility:"]:
            self.assertIn(phrase, skill)
        self.assertIn("evidence.md", critique)
        self.assertNotIn("sync_playwright", critique)  # one capture implementation, in scripts/
        evidence = read("references/evidence.md")
        for phrase in ["It is opt-in", "ATELIER_LEDGER=off", "never a block", "Unattended runs never create it",
                       "measure.js", "atelierMeasure()"]:
            self.assertIn(phrase, evidence)
        agent = (SKILL.parent.parent / "agents" / "atelier-reviewer.md").read_text(encoding="utf-8")
        self.assertIn("evidence.md", agent)

    def test_direction_contract_round(self):
        skill, contract = read("SKILL.md"), read("references/contract.md")
        for phrase in ["review/directions.json", '"picked": true', "--direction", "--references", "the contract cannot"]:
            self.assertIn(phrase, skill)
        self.assertIn("never loosen the contract", skill.lower())
        for pid in ("gradient", "violet-accent", "warm-paper", "tracked-labels", "default-fonts", "centred-hero",
                    "equal-cards", "nested-cards", "glass", "glow", "animation"):
            self.assertIn(f"`{pid}`", contract)  # every pattern id the tool accepts is documented
        for field in ("accent_budget", "type_sizes_max", "spacing_base", "radii", "shadows", "motion", "avoid", "embrace", "extra_faces"):
            self.assertIn(f"`{field}`", contract)
        self.assertIn("Measuring the references", read("references/evidence.md"))
        agent = (SKILL.parent.parent / "agents" / "atelier-reviewer.md").read_text(encoding="utf-8")
        self.assertIn("Direction conformance", agent)

    def test_documented_checks_match_the_tool(self):
        code = read("scripts/atelier.py")
        emitted = set(re.findall(r'_finding\((?:tag \+ )?"([\w-]+)"', code))
        table = read("references/evidence.md").split("## What each check means")[1].split("\n## ")[0]
        documented = set()
        for row in re.findall(r"^\| ([a-z][\w, -]*) \|", table, re.M):
            if row != "Check":
                documented |= {c.strip() for c in row.split(",")}
        self.assertEqual(emitted, documented)


if __name__ == "__main__":
    unittest.main()
