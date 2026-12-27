"""Classify transport failures without disclosing headers, URLs or body content."""

import socket
import ssl

import httpx


def explain(error: Exception) -> str:
    if isinstance(error, httpx.HTTPStatusError):
        code = error.response.status_code
        reason = {
            400: "Invalid request",
            401: "Authentication failed",
            402: "Provider billing or credits require attention",
            403: "Access denied",
            413: "Document too large",
            422: "Request validation failed",
            429: "Request limit reached",
        }.get(code, "Provider request failed")
        return f"HTTP {code} · {reason}"
    if isinstance(error, httpx.ProxyError):
        return "Proxy connection failed"
    if isinstance(error, (httpx.TimeoutException, TimeoutError)):
        return "Request or job polling timed out"
    cause = error
    seen = set()
    while cause is not None and id(cause) not in seen:
        seen.add(id(cause))
        if isinstance(cause, socket.gaierror):
            return f"DNS lookup failed (resolver error {cause.errno}). No HTTP response for this request"
        if isinstance(cause, PermissionError):
            return "Outbound connection denied by the operating system"
        if isinstance(cause, ssl.SSLCertVerificationError):
            return "TLS certificate verification failed"
        if isinstance(cause, ssl.SSLError):
            return "TLS handshake failed"
        cause = cause.__cause__ or cause.__context__
    return "Network request failed"


def stage(error: httpx.HTTPError) -> str:
    try:
        path = error.request.url.path
    except RuntimeError:
        return "Document AI"
    return {
        "extract": "KFS upload",
        "status": "Job polling",
        "results": "Result retrieval",
    }.get(path.rsplit("/", 1)[-1], "Document AI")
