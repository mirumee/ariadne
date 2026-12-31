from base64 import b64decode, b64encode

from ariadne.contrib.relay.types import (
    GlobalIDTuple,
)


def decode_global_id(gid: str) -> GlobalIDTuple:
    # Only split on the first colon, so IDs containing colons
    # round-trip through encode_global_id / decode_global_id.
    type_name, separator, _id = b64decode(gid).decode().partition(":")
    if not separator:
        raise ValueError(f"Invalid global ID: {gid!r}")
    return GlobalIDTuple(type_name, _id)


def encode_global_id(type_name: str, _id: str) -> str:
    return b64encode(f"{type_name}:{_id}".encode()).decode()
