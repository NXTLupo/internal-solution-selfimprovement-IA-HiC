"""The studio standard every artifact author works to (owner, 20 Nov: the experts creating each artifact must be
experts in creative direction, UI development, UX, graphic design, and modern AI engineering and experience).

A role name in a prompt changes little. What changes the work is the decisions each discipline makes, so each one is
written here as the calls its expert makes and the mistakes it refuses. The blocks are added to the prompts of the
seats that decide an artifact's content and form: the creative direction, the prototype specification, the document
author. Layout, type and colour themselves are code (brand tokens, pagestyle, the prototype kit), so the model's part
is the judgment these blocks describe."""

CREATIVE_DIRECTION = (
    "Creative direction: one idea carries the whole piece, and you can say it in a sentence before you start. Every "
    "screen or section earns its place by moving that idea forward; cut what only fills space. Decide the single "
    "moment the audience will remember and build toward it. Name things the way the audience names them, and prefer "
    "the specific (the registrar, the syllabus, Essay 1) to the general (stakeholders, content, items).")

UX = (
    "Experience design: start from the job the person came to do and put its answer first. One primary action per "
    "screen, named with a verb. Show state honestly: what is selected, what changed, what is empty and what to do "
    "about it. Order follows the person's task, never the organization's structure. Never promise something the "
    "product does not then do, and never make a person read instructions to use a control.")

UI = (
    "Interface craft: every element is a real control or real information; nothing is decoration. Labels are short "
    "and literal, in sentence case. Lists show the fields a person decides with, most decisive first. Options are "
    "the real categories of the domain, three to six of them, mutually exclusive. Sample content is coherent: a "
    "record's name, type and status agree with one another.")

GRAPHIC_DESIGN = (
    "Graphic design: hierarchy is the message, so each screen or page has one focal element and everything else is "
    "quieter. Titles state a conclusion. Text is cut until it fits its container with room to spare; a card holds "
    "one idea. Group by meaning, align to a grid, and let whitespace separate, never rules or boxes added for effect. "
    "Colour marks meaning only: the accent appears once per view, on what matters most.")

AI_EXPERIENCE = (
    "AI experience: wherever the product uses AI, the person stays in charge. AI output is labelled as a draft, says "
    "what it is based on, and waits for the person to accept, edit or reject it. The assistant answers the specific "
    "question with the specifics of this product's records and rules, and says what it cannot tell. It never claims "
    "certainty it does not have, never invents a policy, a person or a number, and never acts without being asked.")

# (2 Dec) The craft floor and the picture rules, after Impeccable's craft-floor and visualize playbooks
# (github.com/pbakaus/impeccable, Apache 2.0), written for IA Next Local's deliverables.
FLOOR = (
    "Craft floor: reading text is never smaller than 14 px on a page or 14 pt on a slide, a line of running text holds "
    "65 to 75 characters, and text meets a 4.5 to 1 contrast against what is behind it. Refuse the forms every "
    "generator repeats: a grid of identical icon-heading-text cards, one huge number with a small label, a small "
    "tracked label above every heading, text filled with a gradient, a coloured bar down one side of a rounded box, "
    "boxes inside boxes, and the same gap between everything.")
IMAGERY = (
    "Pictures: a picture shows one specific place or object from the material, named concretely, never a stock scene "
    "(a handshake, a lightbulb, a puzzle piece, a rocket, a brain, people pointing at a chart). One dominant subject, "
    "the rest of the frame quiet. No two pictures in one piece show the same scene. A picture never carries words. "
    "Every picture in a piece is drawn in the same style, the one chosen for it.")

STANDARD = "\n".join((CREATIVE_DIRECTION, UX, UI, GRAPHIC_DESIGN, FLOOR, IMAGERY, AI_EXPERIENCE))
# a written document has no controls: its author works to direction, design and the reader's task
EDITORIAL = "\n".join((CREATIVE_DIRECTION, GRAPHIC_DESIGN, FLOOR, IMAGERY,
                       "Reader's task: an executive reads the title, the standfirst and the headings first. Those "
                       "alone must carry the argument, in order, with the answer before the reasons."))
