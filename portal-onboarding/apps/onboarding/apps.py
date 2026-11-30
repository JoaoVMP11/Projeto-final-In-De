"""Configuração do app de onboarding."""

from django.apps import AppConfig


class OnboardingConfig(AppConfig):
    """App central: checklists, onboardings e tarefas."""

    name = "apps.onboarding"
    verbose_name = "Onboarding"
