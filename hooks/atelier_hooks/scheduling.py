from .decision import deny
from .release import is_release_command
from .unattended import is_yes

# A scheduled prompt reaches the hooks as a user's message, and nothing in it says who wrote it.
USER_ONLY = deny(
    "Atelier: nothing was scheduled. The hooks would read this prompt as the user's release command or as their yes, "
    "and only the user gives those, by typing them in the chat."
)


def check_scheduled_prompt(prompt):
    return USER_ONLY if is_release_command(prompt) or is_yes(prompt) else None
