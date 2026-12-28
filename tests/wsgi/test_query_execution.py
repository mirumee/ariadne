import json
from http import HTTPStatus

import pytest
from werkzeug.test import Client
from werkzeug.wrappers import Response

from ariadne import QueryType, make_executable_schema
from ariadne.compat import GRAPHQL_CORE_3_3
from ariadne.constants import HttpStatusResponse
from ariadne.types import Extension
from ariadne.wsgi import GraphQL

from .factories import create_multipart_request


# Add TestClient to keep test similar to ASGI
class TestClient(Client):
    __test__ = False

    def __init__(self, app):
        super().__init__(app, Response)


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


def test_query_is_executed_for_post_json_request(
    middleware,
    start_response,
    graphql_query_request_factory,
    graphql_response_headers,
    assert_json_response_equals_snapshot,
):
    request = graphql_query_request_factory(query="{ status }")
    result = middleware(request, start_response)
    start_response.assert_called_once_with(
        HttpStatusResponse.OK.value, graphql_response_headers
    )
    assert_json_response_equals_snapshot(result)


def test_complex_query_is_executed_for_post_json_request(
    middleware,
    start_response,
    graphql_query_request_factory,
    graphql_response_headers,
    assert_json_response_equals_snapshot,
):
    request = graphql_query_request_factory(
        query=complex_query, variables=variables, operation_name=operation_name
    )
    result = middleware(request, start_response)
    start_response.assert_called_once_with(
        HttpStatusResponse.OK.value, graphql_response_headers
    )
    assert_json_response_equals_snapshot(result)


def test_complex_query_without_operation_name_executes_successfully(
    middleware,
    start_response,
    graphql_query_request_factory,
    graphql_response_headers,
    assert_json_response_equals_snapshot,
):
    request = graphql_query_request_factory(query=complex_query, variables=variables)
    result = middleware(request, start_response)
    start_response.assert_called_once_with(
        HttpStatusResponse.OK.value, graphql_response_headers
    )
    assert_json_response_equals_snapshot(result)


def test_attempt_execute_complex_query_without_variables_returns_error_json(
    middleware,
    start_response,
    graphql_query_request_factory,
    graphql_response_headers,
):
    request = graphql_query_request_factory(
        query=complex_query, operation_name=operation_name
    )
    result = middleware(request, start_response)
    start_response.assert_called_once_with(
        HttpStatusResponse.BAD_REQUEST.value, graphql_response_headers
    )
    assert json.loads(result[0]) == {
        "data": None,
        "errors": [
            {
                "locations": [{"column": 18, "line": 2}],
                "message": missing_variable_error,
            }
        ],
    }


def test_attempt_execute_query_without_query_entry_returns_error_json(
    middleware,
    start_response,
    graphql_query_request_factory,
    graphql_response_headers,
    assert_json_response_equals_snapshot,
):
    request = graphql_query_request_factory(variables=variables)
    result = middleware(request, start_response)
    start_response.assert_called_once_with(
        HttpStatusResponse.BAD_REQUEST.value, graphql_response_headers
    )
    assert_json_response_equals_snapshot(result)


def test_attempt_execute_query_with_non_string_query_returns_error_json(
    middleware,
    start_response,
    graphql_query_request_factory,
    graphql_response_headers,
    assert_json_response_equals_snapshot,
):
    request = graphql_query_request_factory(query={"test": "error"})
    result = middleware(request, start_response)
    start_response.assert_called_once_with(
        HttpStatusResponse.BAD_REQUEST.value, graphql_response_headers
    )
    assert_json_response_equals_snapshot(result)


def test_attempt_execute_query_with_invalid_variables_returns_error_json(
    middleware,
    start_response,
    graphql_query_request_factory,
    graphql_response_headers,
    assert_json_response_equals_snapshot,
):
    request = graphql_query_request_factory(query=complex_query, variables="invalid")
    result = middleware(request, start_response)
    start_response.assert_called_once_with(
        HttpStatusResponse.BAD_REQUEST.value, graphql_response_headers
    )
    assert_json_response_equals_snapshot(result)


def test_attempt_execute_query_with_invalid_operation_name_string_returns_error_json(
    middleware,
    start_response,
    graphql_query_request_factory,
    graphql_response_headers,
    assert_json_response_equals_snapshot,
):
    request = graphql_query_request_factory(
        query=complex_query, variables=variables, operation_name="otherOperation"
    )
    result = middleware(request, start_response)
    start_response.assert_called_once_with(
        HttpStatusResponse.BAD_REQUEST.value, graphql_response_headers
    )
    assert_json_response_equals_snapshot(result)


def test_attempt_execute_query_with_invalid_operation_name_type_returns_error_json(
    middleware,
    start_response,
    graphql_query_request_factory,
    graphql_response_headers,
    assert_json_response_equals_snapshot,
):
    request = graphql_query_request_factory(
        query=complex_query, variables=variables, operation_name=[1, 2, 3]
    )
    result = middleware(request, start_response)
    start_response.assert_called_once_with(
        HttpStatusResponse.BAD_REQUEST.value, graphql_response_headers
    )
    assert_json_response_equals_snapshot(result)


def test_attempt_execute_anonymous_subscription_over_post_returns_error_json(
    middleware,
    start_response,
    graphql_query_request_factory,
    graphql_response_headers,
    assert_json_response_equals_snapshot,
):
    request = graphql_query_request_factory(query="subscription { ping }")
    result = middleware(request, start_response)
    start_response.assert_called_once_with(
        HttpStatusResponse.BAD_REQUEST.value, graphql_response_headers
    )
    assert_json_response_equals_snapshot(result)


def test_attempt_execute_subscription_over_post_returns_error_json(
    middleware,
    start_response,
    graphql_query_request_factory,
    graphql_response_headers,
    assert_json_response_equals_snapshot,
):
    request = graphql_query_request_factory(
        query="subscription Test { ping }", operation_name="Test"
    )
    result = middleware(request, start_response)
    start_response.assert_called_once_with(
        HttpStatusResponse.BAD_REQUEST.value, graphql_response_headers
    )
    assert_json_response_equals_snapshot(result)


def test_query_is_executed_for_multipart_form_request_with_file(
    middleware, snapshot, start_response, graphql_response_headers
):
    data = """
--------------------------cec8e8123c05ba25
Content-Disposition: form-data; name="operations"

{ "query": "mutation ($file: Upload!) { upload(file: $file) }", "variables": { "file": null } }
--------------------------cec8e8123c05ba25
Content-Disposition: form-data; name="map"

{ "0": ["variables.file"] }
--------------------------cec8e8123c05ba25
Content-Disposition: form-data; name="0"; filename="test.txt"
Content-Type: text/plain

test

--------------------------cec8e8123c05ba25--
    """.rstrip().replace(  # noqa: E501
        "\n", "\r\n"
    )

    request = create_multipart_request(data)
    result = middleware(request, start_response)
    start_response.assert_called_once_with(
        HttpStatusResponse.OK.value, graphql_response_headers
    )
    assert snapshot == result


class CustomExtension(Extension):
    def resolve(self, next_, obj, info, **kwargs):
        value = next_(obj, info, **kwargs)
        return f"={value}="


def test_middlewares_and_extensions_are_combined_in_correct_order(schema):
    def test_middleware(next_fn, *args, **kwargs):
        value = next_fn(*args, **kwargs)
        return f"*{value}*"

    app = GraphQL(schema, extensions=[CustomExtension], middleware=[test_middleware])
    client = TestClient(app)
    response = client.post("/", json={"query": '{ hello(name: "BOB") }'})
    assert response.json == {"data": {"hello": "=*Hello, BOB!*="}}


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


def test_query_with_execution_errors_returns_200_status_code(schema):
    client = TestClient(GraphQL(schema))
    response = client.post("/", json={"query": "{ testError }"})
    assert response.status_code == HTTPStatus.OK
    assert response.json["data"] == {"testError": None}
    assert response.json["errors"][0]["path"] == ["testError"]


def test_query_with_non_null_field_error_returns_200_status_code(
    non_null_error_client,
):
    response = non_null_error_client.post("/", json={"query": "{ items { name } }"})
    assert response.status_code == HTTPStatus.OK
    result = response.json
    assert result["data"] is None
    assert result["errors"][0]["message"] == "Test exception"
    assert result["errors"][0]["path"] == ["items"]


def test_query_with_variable_coercion_error_returns_400_status_code(schema):
    client = TestClient(GraphQL(schema))
    response = client.post(
        "/",
        json={"query": complex_query, "variables": {"name": ["not", "a", "string"]}},
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    result = response.json
    assert result["data"] is None
    assert result["errors"]
    assert "path" not in result["errors"][0]


def test_query_with_validation_error_returns_400_status_code(schema):
    client = TestClient(GraphQL(schema))
    response = client.post("/", json={"query": "{ unknownField }"})
    assert response.status_code == HTTPStatus.BAD_REQUEST
    result = response.json
    assert "data" not in result
    assert result["errors"]
