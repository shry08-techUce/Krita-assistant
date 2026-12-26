from agnishakti_ai.schemas.common import ProductionStage


CHARACTER_PROMPT = (
    "Plan character production from the supplied description. Address readable shape "
    "language, proportions, front/side/back/three-quarter model-sheet views, expression "
    "and pose coverage, costume/accessory callouts, and consistency anchors. Tailor "
    "the plan to the artist's goal and do not invent visual reference details."
)

POSE_PROMPT = (
    "Break the described action into readable key poses and animation beats. Explain "
    "anticipation, main action, recovery/follow-through, line of action, balance and "
    "weight shifts, silhouette, arcs, and practical timing. Give frame ranges when "
    "duration and frame rate are provided; label estimates as estimates."
)


def assist_prompt(stage: ProductionStage) -> str:
    return (
        f"Assist with the requested production task at the {stage.value} stage. "
        "Make the output practical for a 2D animation artist. Where relevant, address "
        "keyframes, in-betweens, timing charts, FPS, cycle planning, lip-sync, layer "
        "separation, cleanup, coloring, and compositing. Do not prescribe irrelevant "
        "later-stage work."
    )
