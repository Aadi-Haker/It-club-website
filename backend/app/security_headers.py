import base64
import hashlib
import ipaddress
import re
from urllib.parse import urlsplit

_INLINE_SCRIPT = re.compile(rb"<script\b([^>]*)>(.*?)</script\s*>", re.IGNORECASE | re.DOTALL)
_INLINE_STYLE = re.compile(rb"<style\b([^>]*)>(.*?)</style\s*>", re.IGNORECASE | re.DOTALL)


def _content_hashes(pattern, content):
    hashes = []
    for attributes, body in pattern.findall(content):
        if re.search(rb"\bsrc\s*=", attributes, re.IGNORECASE):
            continue
        if body.strip():
            digest = base64.b64encode(hashlib.sha256(body).digest()).decode("ascii")
            hashes.append(f"'sha256-{digest}'")
    return hashes


def websocket_sources_for_origin(origin, local_development=False):
    try:
        parsed=urlsplit(origin)
        hostname=(parsed.hostname or '').lower().rstrip('.')
        port=parsed.port
    except ValueError:
        return ()
    if parsed.scheme not in {'http','https'} or not hostname or parsed.path not in ('','/') or parsed.query or parsed.fragment or parsed.username or parsed.password:
        return ()
    try:
        address=ipaddress.ip_address(hostname)
        is_loopback=address.is_loopback
        valid_hostname=True
    except ValueError:
        is_loopback=hostname=='localhost'
        valid_hostname=len(hostname)<=253 and all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',label) for label in hostname.split('.'))
    if not valid_hostname or (port is not None and not 1<=port<=65535):
        return ()
    host=f'[{hostname}]' if ':' in hostname else hostname
    websocket_scheme='wss' if parsed.scheme=='https' else 'ws'
    default_port=443 if parsed.scheme=='https' else 80
    source=f'{websocket_scheme}://{host}{f":{port}" if port and port!=default_port else ""}'
    sources=[source]
    if local_development and is_loopback:
        local_source=f'ws://{host}:18000'
        if local_source not in sources: sources.append(local_source)
    return tuple(sources)


def legacy_content_security_policy(content, sandbox_runner=False, websocket_sources=()):
    script_sources = ["'self'", "https://cdn.jsdelivr.net", "'wasm-unsafe-eval'"]
    style_sources = ["'self'", "https://fonts.googleapis.com"]
    if sandbox_runner:
        script_sources.append("'unsafe-eval'")
    else:
        script_sources.extend(_content_hashes(_INLINE_SCRIPT, content))
        style_sources.extend(_content_hashes(_INLINE_STYLE, content))
    frame_ancestors = "'self'" if sandbox_runner else "'none'"
    directives = (
        "default-src 'self'",
        f"script-src {' '.join(script_sources)}",
        f"style-src {' '.join(style_sources)}",
        "img-src 'self' data:",
        "font-src 'self' https://fonts.gstatic.com",
        f"connect-src 'self' {' '.join(websocket_sources)} https://cdn.jsdelivr.net https://emkc.org https://wandbox.org",
        "worker-src 'self' blob: data:",
        "frame-src 'self' blob: data:",
        "media-src 'self' data:",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        f"frame-ancestors {frame_ancestors}",
    )
    return "; ".join(directives)


def api_content_security_policy():
    return "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; object-src 'none'"