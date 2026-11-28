import os
from dataclasses import dataclass
from importlib.metadata import version

from dotenv import load_dotenv

PROVIDER_KEYS = {
    "openai": ("OPENAI_API_KEY",),
    "anthropic": ("ANTHROPIC_API_KEY",),
    "google": ("GOOGLE_API_KEY", "GEMINI_API_KEY"),
    "gemini": ("GOOGLE_API_KEY", "GEMINI_API_KEY"),
}


@dataclass(frozen=True)
class CrewAIStatus:
    installed_version: str
    model: str | None
    configured_providers: tuple[str, ...]

    @property
    def ready_for_llm_run(self) -> bool:
        if not self.model or "/" not in self.model:
            return False
        provider, _ = self.model.split("/", 1)
        required_keys = PROVIDER_KEYS.get(provider)
        return bool(required_keys) and any(
            key in self.configured_providers for key in required_keys
        )


def get_status() -> CrewAIStatus:
    load_dotenv()
    return CrewAIStatus(
        installed_version=version("crewai"),
        model=os.environ.get("MODEL") or os.environ.get("CREWAI_MODEL") or None,
        configured_providers=tuple(
            key
            for key in dict.fromkeys(
                key for keys in PROVIDER_KEYS.values() for key in keys
            )
            if os.environ.get(key)
        ),
    )


if __name__ == "__main__":
    status = get_status()
    print(f"CrewAI {status.installed_version}")
    print(f"Model configured: {'yes' if status.model else 'no'}")
    print(
        "Provider credentials configured:",
        ", ".join(status.configured_providers) or "none",
    )
    print(f"Ready for an LLM run: {'yes' if status.ready_for_llm_run else 'no'}")
