import json
from http import HTTPStatus

import pytest
from starlette.testclient import TestClient

from ariadne import QueryType, make_executable_schema
from ariadne.asgi import GraphQL
from ariadne.asgi.handlers import (
    GraphQLHTTPHandler,
    GraphQLTransportWSHandler,
    GraphQLWSHandler,
)
from ariadne.compat import GRAPHQL_CORE_3_3
from ariadne.types import Extension

operation_name = "SayHello"
variables = {"name": "Bob"}
complex_query = """
  query SayHello($name: String!) {
    hello(name: $name)
  }
"""


if GRAPHQL_CORE_3_3:
    missing_variable_error = (
        "Variable '$name' has invalid value: "
        "Expected a value of non-null type 'String!' to be provided."
    )
else:
    missing_variable_error = (
        "Variable '$name' of required type 'String!' was not provided."
    )


def test_query_is_executed_for_post_json_request(client, snapshot):
    response = client.post("/", json={"query": "{ status }"})
    assert response.status_code == HTTPStatus.OK
    assert snapshot == response.json()


def test_complex_query_is_executed_for_post_json_request(client, snapshot):
    response = client.post(
        "/",
        json={
            "query": complex_query,
            "variables": variables,
            "operationName": operation_name,
        },
    )
    assert response.status_code == HTTPStatus.OK
    assert snapshot == response.json()


def test_complex_query_without_operation_name_executes_successfully(client, snapshot):
    response = client.post("/", json={"query": complex_query, "variables": variables})
    assert response.status_code == HTTPStatus.OK
    assert snapshot == response.json()


def test_attempt_execute_complex_query_without_variables_returns_error_json(client):
    response = client.post(
        "/", json={"query": complex_query, "operationName": operation_name}
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json() == {
        "data": None,
        "errors": [
            {
                "locations": [{"column": 18, "line": 2}],
                "message": missing_variable_error,
            }
        ],
    }


def test_attempt_execute_query_without_query_entry_returns_error_json(client, snapshot):
    response = client.post("/", json={"variables": variables})
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert snapshot == response.json()


def test_attempt_execute_query_with_non_string_query_returns_error_json(
    client, snapshot
):
    response = client.post("/", json={"query": {"test": "error"}})
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert snapshot == response.json()


def test_attempt_execute_query_with_invalid_variables_returns_error_json(
    client, snapshot
):
    response = client.post("/", json={"query": complex_query, "variables": "invalid"})
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert snapshot == response.json()


def test_attempt_execute_query_with_invalid_operation_name_string_returns_error_json(
    client, snapshot
):
    response = client.post(
        "/",
        json={
            "query": complex_query,
            "variables": variables,
            "operationName": "otherOperation",
        },
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert snapshot == response.json()


def test_attempt_execute_query_with_invalid_operation_name_type_returns_error_json(
    client, snapshot
):
    response = client.post(
        "/",
        json={
            "query": complex_query,
            "variables": variables,
            "operationName": [1, 2, 3],
        },
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert snapshot == response.json()


def test_attempt_execute_anonymous_subscription_over_post_returns_error_json(
    client, snapshot
):
    response = client.post("/", json={"query": "subscription { ping }"})
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert snapshot == response.json()


def test_attempt_execute_subscription_over_post_returns_error_json(client, snapshot):
    response = client.post(
        "/",
        json={
            "query": "subscription Test { ping }",
            "operationName": "Test",
        },
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert snapshot == response.json()


def test_attempt_execute_subscription_with_invalid_query_returns_error_json(
    client, snapshot
):
    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test1",
                "payload": {"query": "subscription { error }"},
            }
        )
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_ERROR
        assert snapshot == response["payload"]


def test_attempt_execute_subscription_with_invalid_query_returns_error_json_graphql_transport_ws(  # noqa: E501
    client_graphql_transport_ws, snapshot
):
    with client_graphql_transport_ws.websocket_connect(
        "/", ["graphql-transport-ws"]
    ) as ws:
        ws.send_json({"type": GraphQLTransportWSHandler.GQL_CONNECTION_INIT})
        ws.send_json(
            {
                "type": GraphQLTransportWSHandler.GQL_SUBSCRIBE,
                "id": "test1",
                "payload": {"query": "subscription { error }"},
            }
        )
        response = ws.receive_json()
        assert response["type"] == GraphQLTransportWSHandler.GQL_CONNECTION_ACK
        response = ws.receive_json()
        assert response["type"] == GraphQLTransportWSHandler.GQL_ERROR
        assert snapshot == response["payload"]


def test_query_is_executed_for_multipart_form_request_with_file(
    client_for_tracing, snapshot
):
    response = client_for_tracing.post(
        "/",
        data={
            "operations": json.dumps(
                {
                    "query": "mutation($file: Upload!) { upload(file: $file) }",
                    "variables": {"file": None},
                }
            ),
            "map": json.dumps({"0": ["variables.file"]}),
        },
        files={"0": ("test.txt", b"hello")},
    )
    assert response.status_code == HTTPStatus.OK
    assert snapshot == response.json()


def test_query_is_executed_for_multipart_request_with_large_file_with_tracing(
    client_for_tracing, snapshot
):
    response = client_for_tracing.post(
        "/",
        data={
            "operations": json.dumps(
                {
                    "query": "mutation($file: Upload!) { upload(file: $file) }",
                    "variables": {"file": None},
                }
            ),
            "map": json.dumps({"0": ["variables.file"]}),
        },
        files={"0": ("test_2.txt", b"\0" * 1024 * 1024)},
    )
    assert response.status_code == HTTPStatus.OK
    assert snapshot == response.json()


class CustomExtension(Extension):
    def resolve(self, next_, obj, info, **kwargs):
        value = next_(obj, info, **kwargs)
        return f"={value}="


def test_middlewares_and_extensions_are_combined_in_correct_order(schema):
    def test_middleware(next_fn, *args, **kwargs):
        value = next_fn(*args, **kwargs)
        return f"*{value}*"

    http_handler = GraphQLHTTPHandler(
        extensions=[CustomExtension], middleware=[test_middleware]
    )
    app = GraphQL(schema, http_handler=http_handler)
    client = TestClient(app)
    response = client.post("/", json={"query": '{ hello(name: "BOB") }'})
    assert response.json() == {"data": {"hello": "=*Hello, BOB!*="}}


def test_query_with_execution_errors_returns_200_status_code(client, snapshot):
    response = client.post("/", json={"query": "{ testError }"})
    assert response.status_code == HTTPStatus.OK
    assert snapshot == response.json()


def test_query_with_syntax_error_returns_400_status_code(client):
    """Unparseable query produces no data entry → 400 per GraphQL over HTTP spec."""
    response = client.post("/", json={"query": "{ invalid syntax !!@ }"})
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert "data" not in response.json()
    assert response.json()["errors"]


def test_schema_not_set(client, snapshot):
    client.app.http_handler.schema = None
    with pytest.raises(TypeError):
        response = client.post(
            "/",
            json={
                "query": complex_query,
                "variables": variables,
                "operationName": operation_name,
            },
        )
        assert response.status_code == HTTPStatus.OK
        assert snapshot == response.json()


non_null_error_type_defs = """
    type Query {
        items: [Item!]!
        status: Boolean
    }

    type Item {
        name: String
    }
"""


def resolve_items_error(*_):
    raise Exception("Test exception")


@pytest.fixture
def non_null_error_client():
    query = QueryType()
    query.set_field("items", resolve_items_error)
    schema = make_executable_schema(non_null_error_type_defs, query)
    return TestClient(GraphQL(schema))


def test_query_with_non_null_field_error_returns_200_status_code(
    non_null_error_client,
):
    response = non_null_error_client.post("/", json={"query": "{ items { name } }"})
    assert response.status_code == HTTPStatus.OK
    result = response.json()
    assert result["data"] is None
    assert result["errors"][0]["message"] == "Test exception"
    assert result["errors"][0]["path"] == ["items"]


def test_query_with_variable_coercion_error_returns_400_status_code(client):
    response = client.post(
        "/",
        json={"query": complex_query, "variables": {"name": ["not", "a", "string"]}},
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    result = response.json()
    assert result["data"] is None
    assert result["errors"]
    assert "path" not in result["errors"][0]


def test_query_with_validation_error_returns_400_status_code(client):
    response = client.post("/", json={"query": "{ unknownField }"})
    assert response.status_code == HTTPStatus.BAD_REQUEST
    result = response.json()
    assert "data" not in result
    assert result["errors"]
