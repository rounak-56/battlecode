"""Does nothing: a punching bag. Useful to check your agent can actually score alone."""
from agent_sdk import ActionBundle, run


def decide(state):
    return ActionBundle()


if __name__ == "__main__":
    run(decide)
