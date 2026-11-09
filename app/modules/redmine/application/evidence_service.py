"""Caso de uso para anexação confirmada de evidências na issue oficial."""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from app.modules.redmine.domain import RedmineIssueUpdateError
from app.modules.redmine.providers.issue_writer import IssueWriter


@dataclass(frozen=True)
class EvidenceFile:
    filename: str
    content_type: str
    content: bytes


@dataclass(frozen=True)
class ConfirmedEvidence:
    attachment_id: int
    filename: str
    content_type: str
    size: int
    content_url: str | None
    origin: str
    already_present: bool = False


@dataclass(frozen=True)
class FailedEvidence:
    filename: str
    message: str


@dataclass(frozen=True)
class EvidenceAttachmentResult:
    requested: int
    attached: tuple[ConfirmedEvidence, ...]
    skipped: tuple[ConfirmedEvidence, ...]
    failed: tuple[FailedEvidence, ...]

    @property
    def confirmed(self) -> tuple[ConfirmedEvidence, ...]:
        return self.attached + self.skipped

    @property
    def partial(self) -> bool:
        return bool(self.failed) and bool(self.confirmed)


class AttachEvidenceUseCase:
    """Envia, associa e confirma cada attachment sem armazenamento paralelo."""

    DESCRIPTION_PREFIX = "GovFlow Evidence | origin="

    def __init__(self, writer: IssueWriter, reader: object) -> None:
        self._writer = writer
        self._reader = reader

    def execute(
        self,
        issue_id: int,
        files: list[EvidenceFile],
        *,
        origin: str,
    ) -> EvidenceAttachmentResult:
        attached: list[ConfirmedEvidence] = []
        skipped: list[ConfirmedEvidence] = []
        failed: list[FailedEvidence] = []
        issue = self._reader.issue(issue_id)
        known = list(getattr(issue, "attachments", None) or [])

        for evidence in files:
            duplicate = self._matching_attachment(known, evidence)
            if duplicate is not None:
                skipped.append(self._confirmed(duplicate, origin, already_present=True))
                continue
            before_ids = {int(item.id) for item in known}
            try:
                self._writer.upload_and_attach(
                    issue_id,
                    evidence.content,
                    evidence.filename,
                    content_type=evidence.content_type,
                    notes=f"Evidência '{evidence.filename}' anexada à demanda.",
                    description=f"{self.DESCRIPTION_PREFIX}{origin}",
                )
                refreshed = self._reader.issue(issue_id)
                refreshed_attachments = list(getattr(refreshed, "attachments", None) or [])
                confirmed = next(
                    (
                        item
                        for item in refreshed_attachments
                        if int(item.id) not in before_ids
                        and item.filename.casefold() == evidence.filename.casefold()
                        and int(item.filesize or 0) == len(evidence.content)
                    ),
                    None,
                )
                if confirmed is None:
                    failed.append(
                        FailedEvidence(
                            evidence.filename,
                            "O Redmine não confirmou a associação do arquivo.",
                        )
                    )
                    known = refreshed_attachments
                    continue
                known = refreshed_attachments
                attached.append(self._confirmed(confirmed, origin))
            except RedmineIssueUpdateError as error:
                failed.append(FailedEvidence(evidence.filename, error.user_message))
            except (httpx.HTTPError, KeyError, TypeError, ValueError):
                failed.append(
                    FailedEvidence(
                        evidence.filename,
                        "Não foi possível confirmar o arquivo no Redmine.",
                    )
                )
        return EvidenceAttachmentResult(
            requested=len(files),
            attached=tuple(attached),
            skipped=tuple(skipped),
            failed=tuple(failed),
        )

    @staticmethod
    def _matching_attachment(attachments: list[object], evidence: EvidenceFile) -> object | None:
        return next(
            (
                item
                for item in attachments
                if item.filename.casefold() == evidence.filename.casefold()
                and int(item.filesize or 0) == len(evidence.content)
            ),
            None,
        )

    @staticmethod
    def _confirmed(
        attachment: object,
        origin: str,
        *,
        already_present: bool = False,
    ) -> ConfirmedEvidence:
        return ConfirmedEvidence(
            attachment_id=int(attachment.id),
            filename=str(attachment.filename),
            content_type=str(attachment.content_type or "application/octet-stream"),
            size=int(attachment.filesize or 0),
            content_url=(str(attachment.content_url) if attachment.content_url else None),
            origin=origin,
            already_present=already_present,
        )
