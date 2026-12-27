from contextvars import ContextVar


_audit_context = ContextVar('zarva_audit_context', default=None)


def set_audit_context(value):
    return _audit_context.set(value)


def reset_audit_context(token):
    _audit_context.reset(token)


def get_audit_context():
    return _audit_context.get() or {}
