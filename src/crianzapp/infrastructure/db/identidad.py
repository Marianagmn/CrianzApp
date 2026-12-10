"""Adaptador PostgreSQL para identidad, sesiones y límites compartidos."""

import hmac
import secrets
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from uuid import UUID, uuid4

from sqlalchemy import Connection, Engine, text

from crianzapp.application.audit.eventos import Accion, Evento, Objeto
from crianzapp.application.identity.cuentas import CuentasTx, digest
from crianzapp.domain.identity.modelo import Cuenta, SesionAutorizada
from crianzapp.infrastructure.db.auditoria import insertar


class IdentidadPostgres:
    def __init__(
        self,
        engine: Engine,
        correlation: Callable[[], UUID] = uuid4,
        registrar_inicio: Callable[[Connection, UUID], None] | None = None,
    ) -> None:
        self.engine = engine
        self.correlation = correlation
        self.registrar_inicio = registrar_inicio

    @contextmanager
    def transaction(self) -> Iterator[CuentasTx]:
        with self.engine.begin() as connection:
            yield TransaccionCuentas(connection, self.correlation, self.registrar_inicio)

    def invitacion_sintetica(self, email: str) -> str:
        if not email.endswith("@example.com"):
            raise ValueError("La invitación sintética requiere example.com")
        token = secrets.token_urlsafe(32)
        with self.engine.begin() as conn:
            conn.execute(
                text("""
                INSERT INTO identity_invitation (digest, email, expires_at)
                VALUES (:digest, :email, clock_timestamp() + interval '1 hour')
                """),
                {"digest": digest(token), "email": email},
            )
        return token

    def use_session(self, token_digest: str, idle: int) -> tuple[UUID, str] | None:
        with self.engine.begin() as conn:
            row = conn.execute(
                text("""
                UPDATE identity_session s SET last_used = clock_timestamp()
                FROM identity_account a
                WHERE s.digest = :digest AND a.id = s.account_id
                  AND a.active AND a.verified_at IS NOT NULL
                  AND s.expires_at > clock_timestamp()
                  AND s.last_used > clock_timestamp() - :idle * interval '1 second'
                RETURNING s.account_id, s.csrf_secret
                """),
                {"digest": token_digest, "idle": idle},
            ).one_or_none()
        return (row.account_id, row.csrf_secret) if row else None

    def purge(self, idle: int) -> None:
        with self.engine.begin() as conn:
            conn.execute(
                text("""
                DELETE FROM identity_session WHERE expires_at <= clock_timestamp()
                  OR last_used <= clock_timestamp() - :idle * interval '1 second'
                """),
                {"idle": idle},
            )
            conn.execute(text("DELETE FROM identity_throttle WHERE expires_at <= clock_timestamp()"))
            conn.execute(text("DELETE FROM identity_token WHERE expires_at <= clock_timestamp()"))
            conn.execute(text("DELETE FROM identity_invitation WHERE expires_at <= clock_timestamp()"))

    def limit(self, secret: bytes, scope: str, maximum: int, window: int, progressive: bool = False) -> bool:
        key = hmac.digest(secret, scope.encode(), "sha256").hex()
        with self.engine.begin() as conn:
            row = conn.execute(
                text("""
                INSERT INTO identity_throttle (scope, attempts, expires_at, blocked_until)
                VALUES (:key, 1, clock_timestamp() + :window * interval '1 second',
                        CASE WHEN :progressive AND :maximum = 1
                             THEN clock_timestamp() + interval '1 second' END)
                ON CONFLICT (scope) DO UPDATE SET
                    attempts = CASE WHEN identity_throttle.expires_at <= clock_timestamp()
                                    THEN 1 ELSE least(identity_throttle.attempts + 1, :ceiling) END,
                    expires_at = CASE WHEN identity_throttle.expires_at <= clock_timestamp()
                                      THEN EXCLUDED.expires_at ELSE identity_throttle.expires_at END,
                    blocked_until = CASE WHEN identity_throttle.expires_at <= clock_timestamp()
                                        THEN EXCLUDED.blocked_until
                                        WHEN :progressive AND identity_throttle.attempts + 1 >= :maximum
                                        THEN clock_timestamp() + interval '1 second' *
                                            power(2, least(identity_throttle.attempts + 1 - :maximum, 8))
                                        ELSE NULL END
                WHERE identity_throttle.blocked_until IS NULL
                   OR identity_throttle.blocked_until <= clock_timestamp()
                   OR identity_throttle.expires_at <= clock_timestamp()
                RETURNING attempts
                """),
                {"key": key, "window": window, "ceiling": maximum + 10, "maximum": maximum, "progressive": progressive},
            ).one_or_none()
        return row is not None and (progressive or row.attempts <= maximum)

    def reset_limit(self, secret: bytes, scope: str) -> None:
        key = hmac.digest(secret, scope.encode(), "sha256").hex()
        with self.engine.begin() as conn:
            conn.execute(text("DELETE FROM identity_throttle WHERE scope = :scope"), {"scope": key})


def sesion_vigente(conn: Connection, session: SesionAutorizada) -> bool:
    """Llamar después de bloquear la cuenta, antes de realizar trabajo sensible."""
    return (
        conn.execute(
            text("""
        SELECT account_id FROM identity_session
        WHERE digest = :digest AND account_id = :account
          AND expires_at > clock_timestamp()
          AND last_used > clock_timestamp() - :idle * interval '1 second'
        FOR UPDATE
        """),
            {"digest": session.digest, "account": session.account_id, "idle": session.idle},
        ).scalar_one_or_none()
        is not None
    )


class TransaccionCuentas:
    def __init__(
        self,
        connection: Connection,
        correlation: Callable[[], UUID],
        registrar_inicio: Callable[[Connection, UUID], None] | None = None,
    ) -> None:
        self.connection = connection
        self.correlation = correlation
        self.registrar_inicio = registrar_inicio

    def account(self, *, email: str | None = None, id: UUID | None = None, lock: bool = False) -> Cuenta | None:
        query = (
            text("""
            SELECT id, password_hash, active, verified_at IS NOT NULL AS verified
            FROM identity_account WHERE email = :email OR id = :id
            FOR UPDATE
            """)
            if lock
            else text("""
            SELECT id, password_hash, active, verified_at IS NOT NULL AS verified
            FROM identity_account WHERE email = :email OR id = :id
            """)
        )
        row = self.connection.execute(query, {"email": email, "id": id}).one_or_none()
        return Cuenta(row.id, row.password_hash, row.active, row.verified) if row else None

    def register(self, id: UUID, email: str, password_hash: str, invitation_digest: str) -> bool:
        return (
            self.connection.execute(
                text("""
            WITH invitation AS (
                DELETE FROM identity_invitation
                WHERE digest = :invitation AND email = :email AND expires_at > clock_timestamp()
                RETURNING email
            )
            INSERT INTO identity_account (id, email, password_hash)
            SELECT :id, email, :password_hash FROM invitation
            ON CONFLICT (email) DO NOTHING RETURNING id
            """),
                {"id": id, "email": email, "password_hash": password_hash, "invitation": invitation_digest},
            ).scalar_one_or_none()
            is not None
        )

    def issue(self, id: UUID, purpose: str, token_digest: str, lifetime: int) -> None:
        self.connection.execute(
            text("""
            INSERT INTO identity_token (digest, account_id, purpose, expires_at)
            VALUES (:digest, :id, :purpose, clock_timestamp() + :lifetime * interval '1 second')
            ON CONFLICT (account_id, purpose) DO UPDATE SET digest = EXCLUDED.digest, expires_at = EXCLUDED.expires_at
            """),
            {"digest": token_digest, "id": id, "purpose": purpose, "lifetime": lifetime},
        )

    def request_recovery(self, email: str, token_digest: str, lifetime: int) -> UUID | None:
        account: UUID | None = self.connection.execute(
            text("""
            WITH eligible AS (
                SELECT id FROM identity_account
                WHERE email = :email AND active AND verified_at IS NOT NULL FOR UPDATE
            )
            INSERT INTO identity_token (digest, account_id, purpose, expires_at)
            SELECT :digest, id, 'recovery', clock_timestamp() + :lifetime * interval '1 second'
            FROM eligible
            ON CONFLICT (account_id, purpose) DO UPDATE
                SET digest = EXCLUDED.digest, expires_at = EXCLUDED.expires_at
            RETURNING account_id
            """),
            {"digest": token_digest, "email": email, "lifetime": lifetime},
        ).scalar_one_or_none()
        return account

    def session_valid(self, session: SesionAutorizada) -> bool:
        return sesion_vigente(self.connection, session)

    def token_account(self, purpose: str, token_digest: str) -> UUID | None:
        result: UUID | None = self.connection.execute(
            text("""
            SELECT account_id FROM identity_token
            WHERE digest = :digest AND purpose = :purpose AND expires_at > clock_timestamp()
            """),
            {"digest": token_digest, "purpose": purpose},
        ).scalar_one_or_none()
        return result

    def consume(self, purpose: str, token_digest: str, id: UUID) -> bool:
        return (
            self.connection.execute(
                text("""
            DELETE FROM identity_token WHERE digest = :digest AND purpose = :purpose
                AND account_id = :id AND expires_at > clock_timestamp()
            RETURNING account_id
            """),
                {"digest": token_digest, "purpose": purpose, "id": id},
            ).scalar_one_or_none()
            is not None
        )

    def verify_account(self, id: UUID) -> None:
        self.connection.execute(
            text("""
            UPDATE identity_account SET verified_at = clock_timestamp() WHERE id = :id AND verified_at IS NULL
            """),
            {"id": id},
        )

    def credential(self, id: UUID, password_hash: str, *, changed: bool) -> None:
        self.connection.execute(
            text("""
            UPDATE identity_account SET password_hash = :password_hash, password_changed_at =
              CASE WHEN :changed THEN clock_timestamp() ELSE password_changed_at END WHERE id = :id
            """),
            {"id": id, "password_hash": password_hash, "changed": changed},
        )

    def start_session(self, id: UUID, token_digest: str, csrf_secret: str, lifetime: int) -> None:
        self.connection.execute(
            text("""
            INSERT INTO identity_session (digest, account_id, csrf_secret, expires_at)
            VALUES (:digest, :id, :csrf, clock_timestamp() + :lifetime * interval '1 second')
            """),
            {"id": id, "digest": token_digest, "csrf": csrf_secret, "lifetime": lifetime},
        )
        if self.registrar_inicio is not None:
            self.registrar_inicio(self.connection, id)

    def end_session(self, token_digest: str) -> UUID | None:
        account: UUID | None = self.connection.execute(
            text("DELETE FROM identity_session WHERE digest = :digest RETURNING account_id"), {"digest": token_digest}
        ).scalar_one_or_none()
        return account

    def audit(self, action: Accion, kind: Objeto, actor: UUID) -> None:
        insertar(self.connection, Evento(action, kind, actor, self.correlation()))

    def invalidate_recovery(self, id: UUID) -> None:
        self.connection.execute(
            text("DELETE FROM identity_token WHERE account_id = :id AND purpose = 'recovery'"), {"id": id}
        )

    def revoke_sessions(self, id: UUID) -> None:
        self.connection.execute(text("DELETE FROM identity_session WHERE account_id = :id"), {"id": id})
