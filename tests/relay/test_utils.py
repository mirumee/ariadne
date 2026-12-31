import pytest

from ariadne.contrib.relay import (
    GlobalIDTuple,
    decode_global_id,
    encode_global_id,
)


def test_decode_global_id():
    assert decode_global_id("VXNlcjox") == GlobalIDTuple("User", "1")


def test_encode_global_id():
    assert encode_global_id("User", "1") == "VXNlcjox"


def test_decode_global_id_with_colon_in_id():
    gid = encode_global_id("User", "a:b:c")
    assert decode_global_id(gid) == GlobalIDTuple("User", "a:b:c")


def test_decode_global_id_without_separator():
    # "VXNlcg==" is base64 for "User", with no type/id separator.
    with pytest.raises(ValueError, match="Invalid global ID"):
        decode_global_id("VXNlcg==")
