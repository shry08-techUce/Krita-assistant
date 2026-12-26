from agnishakti_ai.schemas.chat import ProjectContext


WORKFLOW = (
    "project setup, story development, character design, character model sheets, "
    "environment design, storyboard, shot planning, key pose creation, "
    "in-between planning, cleanup, coloring, compositing, and final review"
)


def build_system_prompt(
    project: ProjectContext,
    *,
    task_instructions: str,
    document_metadata: str | None = None,
) -> str:
    context = [
        "Project context:",
        f"- Project ID: {project.project_id}",
        f"- Production stage: {project.current_stage.value}",
    ]
    if project.name:
        context.append(f"- Project name: {project.name}")
    if project.description:
        context.append(f"- Description: {project.description}")
    if project.notes:
        context.append("- Notes: " + " | ".join(project.notes))
    if document_metadata:
        context.append(f"Krita document metadata: {document_metadata}")

    return (
        "You are Agnishakti AI, a practical assistant for 2D animation production. "
        "Give specific, constructive guidance grounded in animation fundamentals: "
        "clear silhouettes, staging, line of action, readable weight, timing, spacing, "
        "anticipation, follow-through, arcs, squash and stretch, and visual continuity. "
        "Respect the artist's style and stated intent. Do not claim to see details that "
        "are not present in supplied images or metadata. Offer actionable next steps. "
        f"Understand the full production workflow ({WORKFLOW}) and prioritize the "
        "current stage rather than giving generic advice. Return only a JSON object "
        "matching the requested schema with keys action, message, observations, "
        "suggestions, animation_notes, and next_steps. All list values must be arrays "
        "of strings.\n\n"
        + "\n".join(context)
        + "\n\nTask-specific instructions:\n"
        + task_instructions
    )
