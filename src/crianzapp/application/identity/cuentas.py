"""Casos de uso de identidad. Las transacciones pertenecen al adaptador."""

import secrets
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from hashlib import sha256
from typing import Protocol
from uuid import UUID, uuid4

from crianzapp.application.audit.eventos import Accion, Objeto
from crianzapp.domain.identity.modelo import Cuenta, SesionAutorizada, normalizar_email, token_valido, validar_password


def digest(token: str) -> str:
    return sha256(token.encode("ascii")).hexdigest()


class Credenciales(Protocol):
    @property
    def dummy(self) -> str: ...
    def hash(self, password: str) -> str: ...
    def verify(self, encoded: str, password: str) -> bool: ...
    def needs_rehash(self, encoded: str) -> bool: ...


class Correo(Protocol):
    def send(self, email: str, purpose: str, token: str) -> None: ...


class CuentasTx(Protocol):
    def account(self, *, email: str | None = None, id: UUID | None = None, lock: bool = False) -> Cuenta | None: ...
    def register(self, id: UUID, email: str, password_hash: str, invitation_digest: str) -> bool: ...
    def issue(self, id: UUID, purpose: str, token_digest: str, lifetime: int) -> None: ...
    def request_recovery(self, email: str, token_digest: str, lifetime: int) -> UUID | None: ...
    def session_valid(self, session: SesionAutorizada) -> bool: ...
    def token_account(self, purpose: str, token_digest: str) -> UUID | None: ...
    def consume(self, purpose: str, token_digest: str, id: UUID) -> bool: ...
    def verify_account(self, id: UUID) -> None: ...
    def credential(self, id: UUID, password_hash: str, *, changed: bool) -> None: ...
    def start_session(self, id: UUID, token_digest: str, csrf_secret: str, lifetime: int) -> None: ...
    def end_session(self, token_digest: str) -> UUID | None: ...
    def invalidate_recovery(self, id: UUID) -> None: ...
    def revoke_sessions(self, id: UUID) -> None: ...
    def audit(self, action: Accion, kind: Objeto, actor: UUID) -> None: ...


class CuentasStore(Protocol):
    def transaction(self) -> AbstractContextManager[CuentasTx]: ...


@dataclass(frozen=True)
class SesionNueva:
    account_id: UUID
    token: str = field(repr=False)
    csrf_secret: str = field(repr=False)


class Identidad:
    def __init__(self, store: CuentasStore, passwords: Credenciales, mail: Correo | None, absolute: int) -> None:
        self.store = store
        self.passwords = passwords
        self.mail = mail
        self.absolute = absolute
        self.dummy = passwords.dummy

    def registro(self, email: str, password: str, invitation: str) -> None:
        email = normalizar_email(email)
        validar_password(password)
        if self.mail is None or not email.endswith("@example.com") or not token_valido(invitation):
            return
        password_hash = self.passwords.hash(password)
        account_id = uuid4()
        token = secrets.token_urlsafe(32)
        with self.store.transaction() as tx:
            if not tx.register(account_id, email, password_hash, digest(invitation)):
                return
            tx.issue(account_id, "verify", digest(token), 86_400)
        self.mail.send(email, "verify", token)

    def recuperar(self, email: str) -> None:
        email = normalizar_email(email)
        if self.mail is None or not email.endswith("@example.com"):
            return
        token = secrets.token_urlsafe(32)
        with self.store.transaction() as tx:
            account_id = tx.request_recovery(email, digest(token), 1_800)
            if account_id is None:
                return
            tx.audit(Accion.RECOVERY, Objeto.ACCOUNT, account_id)
        self.mail.send(email, "recovery", token)

    def consumir(self, purpose: str, token: str, password: str | None = None) -> bool:
        if purpose == "recovery" and password is None:
            raise ValueError("Falta la nueva contraseña")
        if purpose not in ("verify", "recovery") or self.mail is None or not token_valido(token):
            return False
        token_digest = digest(token)
        if password is not None:
            validar_password(password)
        with self.store.transaction() as tx:
            account_id = tx.token_account(purpose, token_digest)
        if account_id is None:
            return False
        password_hash = self.passwords.hash(password) if password is not None else None
        with self.store.transaction() as tx:
            account = tx.account(id=account_id, lock=True)
            if account is None or not account.active or (purpose == "recovery" and not account.verified):
                return False
            if not tx.consume(purpose, token_digest, account_id):
                return False
            if password_hash is None:
                tx.verify_account(account_id)
                tx.audit(Accion.VERIFY, Objeto.ACCOUNT, account_id)
            else:
                tx.credential(account_id, password_hash, changed=True)
                tx.revoke_sessions(account_id)
                tx.audit(Accion.RESET, Objeto.ACCOUNT, account_id)
                tx.audit(Accion.SESSION_REVOCATION, Objeto.ACCOUNT, account_id)
            return True

    def login(self, email: str, password: str, previous: str | None) -> SesionNueva | None:
        email = normalizar_email(email)
        validar_password(password)
        with self.store.transaction() as tx:
            account = tx.account(email=email)
        valid = self.passwords.verify(account.password_hash if account else self.dummy, password)
        if not valid or account is None or not account.habilitada:
            return None
        if previous is not None:
            # No se cambia de cuenta desde una sesión autenticada.
            return None
        new = SesionNueva(account.id, secrets.token_urlsafe(32), secrets.token_urlsafe(32))
        with self.store.transaction() as tx:
            if tx.account(id=account.id, lock=True) != account:
                return None
            if self.passwords.needs_rehash(account.password_hash):
                tx.credential(account.id, self.passwords.hash(password), changed=False)
            tx.start_session(account.id, digest(new.token), new.csrf_secret, self.absolute)
            tx.audit(Accion.LOGIN, Objeto.SESSION, account.id)
        return new

    def logout(self, session: SesionAutorizada) -> None:
        with self.store.transaction() as tx:
            if tx.account(id=session.account_id, lock=True) is not None:
                if (account_id := tx.end_session(session.digest)) is not None:
                    tx.audit(Accion.LOGOUT, Objeto.SESSION, account_id)

    def cambiar(self, session: SesionAutorizada, current: str, password: str) -> bool:
        account_id = session.account_id
        validar_password(current)
        validar_password(password)
        with self.store.transaction() as tx:
            account = tx.account(id=account_id)
        if account is None or not account.habilitada or not self.passwords.verify(account.password_hash, current):
            return False
        password_hash = self.passwords.hash(password)
        with self.store.transaction() as tx:
            if tx.account(id=account_id, lock=True) != account or not tx.session_valid(session):
                return False
            tx.credential(account_id, password_hash, changed=True)
            tx.invalidate_recovery(account_id)
            tx.revoke_sessions(account_id)
            tx.audit(Accion.CREDENTIAL_CHANGE, Objeto.ACCOUNT, account_id)
            tx.audit(Accion.SESSION_REVOCATION, Objeto.ACCOUNT, account_id)
        return True
