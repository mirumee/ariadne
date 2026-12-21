from http import HTTPStatus

import pytest
from graphql import GraphQLError

from ariadne import QueryType, make_executable_schema
from examples import flask_integration_example


@pytest.fixture
def example_client(monkeypatch):
    query = QueryType()

    @query.field("hello")
    def resolve_hello(_, info, name):
        return f"Hello, {name}!"

    @query.field("broken")
    @query.field("nullableBroken")
    def resolve_broken(*_):
        raise GraphQLError("Resolver failed")

    schema = make_executable_schema(
        """
        type Query {
            hello(name: String!): String!
            broken: String!
            nullableBroken: String
        }
        """,
        query,
    )
    monkeypatch.setattr(flask_integration_example, "schema", schema)
    return flask_integration_example.app.test_client()


def test_execution_error_with_null_data_returns_200(example_client):
    response = example_client.post("/graphql", json={"query": "{ broken }"})
    assert response.status_code == HTTPStatus.OK
    assert response.json["data"] is None
    assert response.json["errors"][0]["path"] == ["broken"]


def test_partial_data_with_execution_error_returns_200(example_client):
    response = example_client.post(
        "/graphql", json={"query": '{ hello(name: "Flask") nullableBroken }'}
    )
    assert response.status_code == HTTPStatus.OK
    assert response.json["data"] == {"hello": "Hello, Flask!", "nullableBroken": None}
    assert response.json["errors"][0]["path"] == ["nullableBroken"]


@pytest.mark.parametrize("query", ["{", "{ unknownField }"])
def test_invalid_query_returns_400(example_client, query):
    response = example_client.post("/graphql", json={"query": query})
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert "data" not in response.json


def test_invalid_variable_returns_400(example_client):
    response = example_client.post(
        "/graphql",
        json={"query": "query ($name: String!) { hello(name: $name) }"},
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert "path" not in response.json["errors"][0]
