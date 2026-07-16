"""Infraestrutura read-only de administração do Redmine."""

from app.modules.redmine.admin.detector import AdminDoctor, ContainerDetector

__all__ = ["AdminDoctor", "ContainerDetector"]
